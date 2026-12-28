"""www.<domain> must redirect to the portfolio like resume.<domain> does."""
from pathlib import Path

INFRA = Path(__file__).resolve().parents[1] / "infra"


def test_www_is_an_alias_of_the_redirect_distribution():
    cf = (INFRA / "cloudfront.tf").read_text()
    assert '"www.${var.domain_name}"' in cf


def test_www_has_a_dns_record_pointing_at_the_redirect():
    r53 = (INFRA / "route53.tf").read_text()
    block = r53.split('resource "aws_route53_record" "www_redirect"')[1].split("\n}\n")[0]
    assert 'name    = "www.${var.domain_name}"' in block
    assert "aws_cloudfront_distribution.resume_redirect.domain_name" in block
