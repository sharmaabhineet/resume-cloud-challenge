import json

import pytest
from conftest import FakeS3, bedrock_reply

import github_fetcher as gf


def repo(name, pushed="2026-12-01T00:00:00Z", private=False, fork=False, archived=False, desc="d", lang="Python"):
    return {"name": name, "description": desc, "url": f"https://github.com/sharmaabhineet/{name}", "isPrivate": private,
            "isFork": fork, "isArchived": archived, "pushedAt": pushed, "updatedAt": "2020-01-01T00:00:00Z",
            "stargazerCount": 0, "forkCount": 0, "primaryLanguage": {"name": lang},
            "repositoryTopics": {"nodes": [{"topic": {"name": "ai"}}]}}


def data(pinned, recent):
    return {"user": {"pinnedItems": {"nodes": pinned}, "repositories": {"nodes": recent}}}


ACTIVITY = {"user": {"contributionsCollection": {
    "totalCommitContributions": 2, "totalPullRequestContributions": 1, "totalIssueContributions": 0,
    "totalRepositoriesWithContributedCommits": 2, "totalPullRequestReviewContributions": 0,
    "restrictedContributionsCount": 300, "contributionCalendar": {"totalContributions": 303},
    "commitContributionsByRepository": [
        {"repository": {"nameWithOwner": "sharmaabhineet/gyaan", "isPrivate": False}},
        {"repository": {"nameWithOwner": "sharmaabhineet/secret", "isPrivate": True}}]}}}


def fake_github(repos_data, rate_limited=False):
    seen = []

    def graphql(query, variables=None):
        if rate_limited:
            raise gf.RateLimited("GitHub rate limit (403)")
        return ACTIVITY if "contributionsCollection" in query else repos_data

    def rest(path):
        seen.append(path)
        return [{"commit": {"message": "feat: deterministic prompt\n\nbody"}}]
    return (graphql, rest), seen


def test_pinned_first_then_recent_public_filling_up():
    out = gf.select_repos(data([repo("resume-cloud-challenge")],
                               [repo("gyaan", "2026-09-17T12:00:00Z"), repo("resume-cloud-challenge"),
                                repo("grpc-java", fork=True), repo("old", archived=True),
                                repo("sharmaabhineet"), repo("hidden", private=True), repo("ml-notes"),
                                repo("Coursera_Capstone", "2020-09-18T00:00:00Z")]),
                          max_repos=6, now=gf.datetime(2026, 12, 10, tzinfo=gf.timezone.utc))
    assert [r["name"] for r in out] == ["resume-cloud-challenge", "gyaan", "ml-notes"]  # 2020 repo is too old


def test_old_pinned_repo_still_shows():
    out = gf.select_repos(data([repo("SnipeIt", "2015-10-20T00:00:00Z")], []), now=gf.datetime(2026, 12, 10, tzinfo=gf.timezone.utc))
    assert [r["name"] for r in out] == ["SnipeIt"]


def test_private_pinned_repo_is_never_a_card():
    out = gf.select_repos(data([repo("secret", private=True)], [repo("gyaan")]))
    assert [r["name"] for r in out] == ["gyaan"] and all(r["private"] is False for r in out)


def test_metadata_uses_last_push_and_respects_limit():
    out = gf.select_repos(data([], [repo(f"r{i}", f"2026-0{i + 1}-01T00:00:00Z") for i in range(8)]), max_repos=3,
                          now=gf.datetime(2026, 12, 10, tzinfo=gf.timezone.utc))
    assert len(out) == 3 and out[0]["updated_at"] == out[0]["pushed_at"] == "2026-01-01T00:00:00Z"
    assert out[0]["language"] == "Python" and out[0]["topics"] == ["ai"]


def test_handler_writes_repos_and_crawlable_page_without_private_content():
    gh, seen = fake_github(data([repo("resume-cloud-challenge")], [repo("gyaan", desc="An <AI> system")]))
    s3 = FakeS3()
    prompts = []

    def invoke(body):
        prompts.append(json.loads(body)["messages"][0]["content"])
        return bedrock_reply("Builds AI-native systems.")
    r = gf.handler({}, None, s3=s3, github=gh, invoke=invoke)
    assert r["statusCode"] == 200 and set(s3.puts) == {"repos.json", "code.html"}
    out = json.loads(s3.objects["repos.json"])
    assert [x["name"] for x in out["repos"]] == ["resume-cloud-challenge", "gyaan"]
    assert out["ai_summary"] == "Builds AI-native systems." and "contributed_repos" not in out["activity"]
    assert all("secret" not in p for p in seen)  # no content read from private repos
    assert "untrusted" in prompts[0] and "<data>" in prompts[0]
    page = s3.objects["code.html"].decode()
    assert "An &lt;AI&gt; system" in page and "https://github.com/sharmaabhineet/gyaan" in page


def test_private_themes_go_into_prompt_only_as_written():
    p = gf.summary_prompt([gf._card(repo("gyaan"))], {"contributions_30d": 10, "private_contributions_30d": 8}, [],
                          private_work=["A personal finance app with conservative cash-flow alerts"])
    assert "A personal finance app with conservative cash-flow alerts" in p and "never invent" in p


def test_failed_summary_keeps_previous():
    gh, _ = fake_github(data([], [repo("gyaan")]))
    s3 = FakeS3({"repos.json": {"ai_summary": "Earlier good summary."}})

    def broken(body):
        raise RuntimeError("throttled")
    gf.handler({}, None, s3=s3, github=gh, invoke=broken)
    assert json.loads(s3.objects["repos.json"])["ai_summary"] == "Earlier good summary."


def test_rate_limit_keeps_previous_repos():
    gh, _ = fake_github(None, rate_limited=True)
    s3 = FakeS3({"repos.json": {"repos": [{"name": "old"}]}})
    with pytest.raises(gf.RateLimited):
        gf.handler({}, None, s3=s3, github=gh, invoke=lambda b: bedrock_reply("x"))
    assert s3.puts == []


def test_no_public_repos_skips_write():
    gh, _ = fake_github(data([], []))
    s3 = FakeS3()
    assert gf.handler({}, None, s3=s3, github=gh)["skipped"] is True and s3.puts == []
