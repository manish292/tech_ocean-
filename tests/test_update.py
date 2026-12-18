import sys, types, json, io
sys.path.insert(0, "addon/globalPlugins/trackpadGestures")
sys.modules["logHandler"]=types.SimpleNamespace(log=types.SimpleNamespace(info=print, warning=print))
import updateCheck as u
bad=0
def check(label, got, want):
    global bad; ok=got==want; bad+=not ok; print("OK " if ok else "BAD", label, got)
check("versions", [u.parseVersion(x) for x in ("v0.6.0","0.5","v1.10.2-beta","x")], [(0,6,0),(0,5),(1,10,2),None])
check("newer", [u.isNewer("v0.6.0","0.5.0"), u.isNewer("v0.5.0","0.5.0"), u.isNewer("v0.5","0.5.0"), u.isNewer("v0.10.0","0.9.9"), u.isNewer("v0.4.9","0.5.0")], [True,False,False,True,False])
class R(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self,*a): pass
def fake(data):
    u._open=lambda url: R(json.dumps(data).encode())
fake({"tag_name":"v0.6.0","body":"notes","assets":[{"name":"readme.txt","browser_download_url":"https://github.com/a"},{"name":"trackpadGestures-0.6.0.nvda-addon","browser_download_url":"https://github.com/manish292/tech_ocean-/releases/download/v0.6.0/trackpadGestures-0.6.0.nvda-addon"}]})
check("finds the add-on file", u.findLatest()[:3], ("v0.6.0","https://github.com/manish292/tech_ocean-/releases/download/v0.6.0/trackpadGestures-0.6.0.nvda-addon","trackpadGestures-0.6.0.nvda-addon"))
fake({"tag_name":"v0.6.0","assets":[{"name":"evil.nvda-addon","browser_download_url":"https://example.com/evil.nvda-addon"}]})
check("ignores files not on GitHub", u.findLatest(), None)
try: u.download("https://example.com/x.nvda-addon","x.nvda-addon"); got="downloaded"
except ValueError: got="refused"
check("refuses other hosts", got, "refused")
print("bad:", bad)
