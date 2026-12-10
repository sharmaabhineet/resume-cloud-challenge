"""Lambda unit tests: no AWS, no network. Clients are passed in as fakes."""
import io
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
os.environ.setdefault("S3_BUCKET", "test-bucket")
os.environ.setdefault("GITHUB_PAT_SECRET_ARN", "arn:aws:secretsmanager:us-east-1:000000000000:secret:test")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "infra" / "lambda"))


class FakeS3:
    def __init__(self, objects=None):
        self.objects = dict(objects or {})
        self.puts = []

    def get_object(self, Bucket, Key):
        if Key not in self.objects:
            raise KeyError(Key)
        return {"Body": io.BytesIO(self.objects[Key] if isinstance(self.objects[Key], bytes)
                                   else json.dumps(self.objects[Key]).encode())}

    def put_object(self, Bucket, Key, Body, **kw):
        self.puts.append(Key)
        self.objects[Key] = Body if isinstance(Body, bytes) else Body.encode()


def bedrock_reply(text):
    return {"body": io.BytesIO(json.dumps({"content": [{"text": text}]}).encode())}
