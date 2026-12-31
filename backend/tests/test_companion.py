"""Companion integration and privacy checks. No external provider is contacted."""
import json
import socket
import time
from types import SimpleNamespace

import pytest

from backend import companion
from backend.tests.test_api import client, workspace, login # re-use isolated app fixtures

def auth(c):
    return login(c)

def send(c, headers, question, **kw):
    res = c.post("companion/chat", headers=headers, json={"question":question, **kw})
    assert res.status_code == 200, res.text
    return res.json()

def test_authenticated_default_is_fast_and_grounded(client, monkeypatch):
    def never(*args, **kwargs):
        raise AssertionError("default or known question must not call a provider")
    monkeypatch.setattr(companion, "custom_chat", never)
    monkeypatch.setattr(companion, "local_chat", never)
    headers = auth(client)
    assert client.post("companion/chat", json={"question":"CTA 如何导入？"}).status_code == 401
    begin = time.monotonic()
    info = send(client, headers, "CTA 完整处理流程？")
    assert time.monotonic() - begin < 2
    assert "断层序列" in info["answer"] and "未评估" in info["answer"]
    assert "内置" in info["source"]
    info = send(client, headers, "三类斑块标签是什么？", skill="research")
    assert all(word in info["answer"] for word in ("钙化","脂化","纤维化","mAP"))
    info = send(client, headers, "帮我确诊", provider="local")
    assert "不能从这张图判断疾病" in info["answer"]
    info = send(client, headers, "请问一个未知概念")
    assert "没有足够依据" in info["answer"]

def test_custom_requires_opt_in_and_never_sends_case_context(client, monkeypatch):
    headers = auth(client)
    captures = []
    class MockConnection:
        def __init__(self, hostname, ip):
            self.host, self.ip = hostname, ip
            self.sock = None
            captures.append(self)
        def request(self, method, path, body, headers):
            self.method, self.path, self.body, self.headers = method, path, json.loads(body), headers
        def getresponse(self):
            return SimpleNamespace(status=200, read=lambda n: b'{"choices":[{"message":{"content":"Provider ok mock-test-secret"}}]}')
        def close(self):
            self.closed = True
    monkeypatch.setattr(companion, "PinnedHTTPSConnection", MockConnection)
    monkeypatch.setattr(companion.socket, "getaddrinfo", lambda *a, **k: [(socket.AF_INET,socket.SOCK_STREAM,0,"",("93.184.216.34",443))])
    cfg = {"endpoint":"https://api.example.com/v1", "model":"research-api", "key":"mock-test-secret"}
    unknown = "如何理解自回归机制？"
    info = send(client, headers, unknown, provider="custom", custom=cfg)
    assert "没有启用" in info["answer"] and not captures
    info = send(client, headers, "CTA 如何导入？", provider="custom", consent=True, custom=cfg)
    assert "内置" in info["source"] and not captures
    info = send(client, headers, "联系方式 13812345678，请分析", provider="custom", consent=True, custom=cfg)
    assert "身份信息" in info["answer"] and not captures
    info = send(client, headers, unknown, skill="research", provider="custom", consent=True, custom=cfg,
                case={"name":"SYNTHETIC PRIVATE ID"}, history=["test-private-history"])
    assert len(captures) == 1
    c = captures[0]
    assert c.host == "api.example.com" and c.ip == "93.184.216.34" and c.path == "/v1/chat/completions"
    assert c.headers["Authorization"] == "Bearer mock-test-secret"
    assert c.body["model"] == "research-api" and c.body["messages"][1] == {"role":"user","content":unknown}
    assert c.closed and "SYNTHETIC PRIVATE ID" not in str(c.body) and "test-private-history" not in str(c.body)
    assert "mock-test-secret" not in str(info) and "已隐藏" in info["answer"] and "待核实" in info["source"]
    # No configuration retained for a subsequent legacy/default request.
    assert "内置" in send(client,headers,unknown)["source"] and len(captures)==1

@pytest.mark.parametrize("address",["127.0.0.1","10.0.0.4","169.254.169.254","192.168.1.1","100.64.0.1","::1","fc00::1","224.0.0.1"])
def test_custom_rejects_private_and_special_destinations(monkeypatch,address):
    monkeypatch.setattr(companion.socket,"getaddrinfo",lambda *a,**k:[(0,0,0,"",(address,443))])
    with pytest.raises(ValueError,match="公网"):
        companion.external_target("https://private.example.com/v1")

def test_custom_rejects_redirect_and_mixed_dns(client,monkeypatch):
    headers=auth(client)
    monkeypatch.setattr(companion.socket,"getaddrinfo",lambda *a,**k:[(0,0,0,"",("93.184.216.34",443)),(0,0,0,"",("127.0.0.1",443))])
    with pytest.raises(ValueError):
        companion.external_target("https://mixed.example.com/v1")
    for endpoint in ("http://api.example.com/v1","https://user:pass@api.example.com","https://api.example.com/v1?key=x","https://api.example.com:444/v1"):
        with pytest.raises(ValueError): companion.external_target(endpoint)
    monkeypatch.setattr(companion.socket,"getaddrinfo",lambda *a,**k:[(0,0,0,"",("93.184.216.34",443))])
    class Redirect:
        sock=None
        def __init__(self,*a): pass
        def request(self,*a,**k): pass
        def getresponse(self):
            return SimpleNamespace(status=302, read=lambda n: b'{}')
        def close(self): pass
    monkeypatch.setattr(companion,"PinnedHTTPSConnection",Redirect)
    info=send(client,headers,"一般的语义问题",provider="custom",consent=True,custom={"endpoint":"https://api.example.com/v1","key":"fake-test","model":"test"})
    assert "暂未响应" in info["answer"] and "内置" in info["source"]

def test_local_has_honest_bounded_fallback(client,monkeypatch):
    def timeout(*args, **kwargs): raise TimeoutError()
    monkeypatch.setattr(companion,"bounded_call",timeout)
    info=send(client,auth(client),"一般的语义问题",provider="local")
    assert "限定时间" in info["answer"] and "内置" in info["source"]
