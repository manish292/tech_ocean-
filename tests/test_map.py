import sys; sys.path.insert(0, "addon/globalPlugins/trackpadGestures")
from recognizer import Recognizer
from edges import EdgeDetector
from touchpadMap import TouchpadMap, MappedInput, MapRecorder
bad=0
def check(label, got, want):
    global bad; ok=got==want; bad+=not ok; print("OK " if ok else "BAD", label, got)
def line(a,b,n=20): return [(a[0]+(b[0]-a[0])*k/n, a[1]+(b[1]-a[1])*k/n) for k in range(n+1)]

# --- recording a map ---
ev=[]; t=[0.0]
rec=MapRecorder(lambda s: ev.append(("noted",s)), lambda m: ev.append(("done",m.toString())),
                lambda w,h: ev.append(("small",round(w,2),round(h,2))), lambda: ev.append("timeout"), lambda: t[0])
path=line((0.5,0.2),(0.2,0.2))+line((0.2,0.2),(0.2,0.8))+line((0.2,0.8),(0.8,0.8))+line((0.8,0.8),(0.8,0.2))+line((0.8,0.2),(0.5,0.2))
for p in path: t[0]+=0.03; rec.feed({1:p}, t[0])
t[0]+=0.03; rec.feed({}, t[0])
check("borders noted on every side", sorted({e[1] for e in ev if e[0]=="noted"}), ["bottom","left","right"])
check("map saved", [e for e in ev if e[0]=="done"], [("done","0.2000,0.8000,0.2000,0.8000")])
# too small, then timeout
ev.clear(); t=[0.0]
rec=MapRecorder(lambda s:None, lambda m: ev.append("done"), lambda w,h: ev.append("small"), lambda: ev.append("timeout"), lambda: t[0])
for p in line((0.5,0.5),(0.6,0.5)): t[0]+=0.1; rec.feed({1:p}, t[0])
t[0]+=0.1; rec.feed({}, t[0]); t[0]+=61; rec.tick(t[0])
check("small drag, then timeout", ev, ["small","timeout"])
check("two fingers ignored while mapping", (lambda r:(r.feed({1:(0.1,0.1),2:(0.9,0.9)},1.0), r._box)[1])(MapRecorder(None,None,None,None,lambda:0)), None)

# --- using a map ---
m=TouchpadMap.fromString("0.2000,0.8000,0.2000,0.8000")
check("convert corners", tuple(tuple(round(x,3) for x in m.convert(*q)) for q in ((0.2,0.2),(0.8,0.8),(0.5,0.5))), ((0.0,0.0),(1.0,1.0),(0.5,0.5)))
check("bad or tiny maps rejected", (TouchpadMap.fromString(""), TouchpadMap.fromString("0.1,0.2,0.1,0.9")), (None,None))
def run(points, mp, fingerStart=None, ignore=True, extra=None):
    out=[]; edges=[]
    r=Recognizer(out.append, None, lambda: True)
    mi=MappedInput(EdgeDetector(r, lambda n,p: edges.append(n)), mp, ignore)
    tt=0.0
    for p in points:
        tt+=0.3/len(points); c={1:p}
        if extra: c[2]=extra
        mi.feed(c, 0.6, tt)
    tt+=0.01; mi.feed({}, 0.6, tt)
    for _ in range(20): tt+=0.04; mi.tick(tt)
    return out, edges
# a 12% swipe of the whole pad is 20% of a 60% map: a normal swipe
check("short swipe counts inside map", run(line((0.4,0.5),(0.52,0.5)), m)[0], ["swipeRight"])
check("same swipe without a map is too short", run(line((0.4,0.5),(0.52,0.5)), None)[0], [])
check("edge swipe from the mapped edge", run(line((0.5,0.21),(0.5,0.32)), m)[1], ["edgeSwipeTop"])
check("palm outside the map is ignored", run(line((0.4,0.5),(0.6,0.5)), m, extra=(0.95,0.95))[0], ["swipeRight"])
check("touch starting outside the map does nothing", run(line((0.05,0.5),(0.4,0.5)), m), ([],[]))
check("...unless ignoring is turned off (it is then an edge swipe from the left)", run(line((0.05,0.5),(0.4,0.5)), m, ignore=False), ([],["edgeSwipeLeft"]))
check("aspect of mapped area", round(m.aspect(0.6),3), 0.6)
print("bad:", bad)
