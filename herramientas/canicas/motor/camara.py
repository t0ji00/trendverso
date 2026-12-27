import sys,math
def lee(f):return [[float(x) for x in l.split()] for l in open(f) if l.count(' ')==5]
for f in sys.argv[1:]:
    r=lee(f);v=[]
    for a,b in zip(r,r[1:]):
        dy=(b[1]-a[1]+180)%360-180;v.append((a[0],dy/.05,(b[2]-a[2])/.05,math.dist(a[3:],b[3:])/.05))
    ac=[(v[i][0],math.hypot(v[i+2][1]-v[i-2][1],v[i+2][2]-v[i-2][2])/.2) for i in range(2,len(v)-2)]
    print(f,'giro max por tramo de 2 s (grados/s: lado, arriba | aceleracion)')
    print(' '.join('%d:%.0f,%.0f|%.0f'%(s,max((abs(x[1]) for x in v if s<=x[0]<s+2),default=0),max((abs(x[2]) for x in v if s<=x[0]<s+2),default=0),max((x[1] for x in ac if s<=x[0]<s+2),default=0)) for s in range(0,76,2)))
