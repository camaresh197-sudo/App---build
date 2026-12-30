// Small mesh kit for build_jake.py: z-buffer raster, nearest point and ray tests on triangles (BVH). gcc -O3 -march=native -fopenmp -shared -fPIC
#include <stdlib.h>
#include <math.h>
#include <string.h>
typedef struct { float lo[3], hi[3]; int a, b, n; } Node;      // n>0: leaf, a = first; else children a, b
typedef struct { Node *nd; int nn; int *ix; const float *v; const int *f; int nf; } Bvh;
static float *C_; static int ax_;
static int cmp(const void *a, const void *b){ float d = C_[3 * *(const int*)a + ax_] - C_[3 * *(const int*)b + ax_]; return d < 0 ? -1 : d > 0; }
static int bld(Bvh *B, int s, int n){
	int me = B->nn++; Node *N = &B->nd[me]; for (int k = 0; k < 3; k++){ N->lo[k] = 1e30f; N->hi[k] = -1e30f; }
	float cl[3] = {1e30f,1e30f,1e30f}, ch[3] = {-1e30f,-1e30f,-1e30f};
	for (int i = s; i < s + n; i++){ int t = B->ix[i]; for (int c = 0; c < 3; c++) for (int k = 0; k < 3; k++){ float x = B->v[3 * B->f[3*t+c] + k]; if (x < N->lo[k]) N->lo[k] = x; if (x > N->hi[k]) N->hi[k] = x; } for (int k = 0; k < 3; k++){ float x = C_[3*t+k]; if (x < cl[k]) cl[k] = x; if (x > ch[k]) ch[k] = x; } }
	if (n <= 4){ N->a = s; N->n = n; return me; }
	int ax = 0; for (int k = 1; k < 3; k++) if (ch[k] - cl[k] > ch[ax] - cl[ax]) ax = k;
	ax_ = ax; qsort(B->ix + s, n, sizeof(int), cmp);
	int l = bld(B, s, n / 2), r = bld(B, s + n / 2, n - n / 2); B->nd[me].a = l; B->nd[me].b = r; B->nd[me].n = 0; return me;
}
void *bvh_new(const float *v, const int *f, int nf){
	Bvh *B = malloc(sizeof *B); B->v = v; B->f = f; B->nf = nf; B->nn = 0; B->nd = malloc(sizeof(Node) * (2 * nf + 2)); B->ix = malloc(sizeof(int) * nf); C_ = malloc(sizeof(float) * 3 * nf);
	for (int t = 0; t < nf; t++){ B->ix[t] = t; for (int k = 0; k < 3; k++) C_[3*t+k] = (v[3*f[3*t]+k] + v[3*f[3*t+1]+k] + v[3*f[3*t+2]+k]) / 3; }
	bld(B, 0, nf); free(C_); return B; }
void bvh_free(void *p){ Bvh *B = p; free(B->nd); free(B->ix); free(B); }
static float bd(const Node *N, const float *p){ float s = 0; for (int k = 0; k < 3; k++){ float d = p[k] < N->lo[k] ? N->lo[k] - p[k] : p[k] > N->hi[k] ? p[k] - N->hi[k] : 0; s += d * d; } return s; }
static float ptri(const float *p, const float *a, const float *b, const float *c, float *w){      // Ericson
	float ab[3], ac[3], ap[3], bp[3], cp[3]; for (int k = 0; k < 3; k++){ ab[k]=b[k]-a[k]; ac[k]=c[k]-a[k]; ap[k]=p[k]-a[k]; bp[k]=p[k]-b[k]; cp[k]=p[k]-c[k]; }
#define D(x,y) (x[0]*y[0]+x[1]*y[1]+x[2]*y[2])
	float d1=D(ab,ap),d2=D(ac,ap),d3=D(ab,bp),d4=D(ac,bp),d5=D(ab,cp),d6=D(ac,cp),vc=d1*d4-d3*d2,vb=d5*d2-d1*d6,va=d3*d6-d5*d4;
	if (d1<=0&&d2<=0){w[0]=1;w[1]=w[2]=0;} else if (d3>=0&&d4<=d3){w[1]=1;w[0]=w[2]=0;} else if (vc<=0&&d1>=0&&d3<=0){float t=d1/(d1-d3);w[0]=1-t;w[1]=t;w[2]=0;}
	else if (d6>=0&&d5<=d6){w[2]=1;w[0]=w[1]=0;} else if (vb<=0&&d2>=0&&d6<=0){float t=d2/(d2-d6);w[0]=1-t;w[1]=0;w[2]=t;}
	else if (va<=0&&d4-d3>=0&&d5-d6>=0){float t=(d4-d3)/((d4-d3)+(d5-d6));w[0]=0;w[1]=1-t;w[2]=t;} else {float q=1/(va+vb+vc);w[1]=vb*q;w[2]=vc*q;w[0]=1-w[1]-w[2];}
	float s=0; for (int k=0;k<3;k++){float d=a[k]*w[0]+b[k]*w[1]+c[k]*w[2]-p[k]; s+=d*d;} return s; }
// nearest triangle to each point; with nq (normals) and cosmin, only triangles that face the same way
void bvh_near(void *p, const float *q, const float *nq, float cosmin, int n, int *tri, float *w, float *dist){
	Bvh *B = p;
#pragma omp parallel for schedule(dynamic, 256)
	for (int i = 0; i < n; i++){ const float *P = q + 3*i; float best = 1e30f; int bt = -1; float bw[3] = {1,0,0}; int st[128], sp = 0; st[sp++] = 0;
		while (sp){ Node *N = &B->nd[st[--sp]]; if (bd(N, P) >= best) continue;
			if (N->n){ for (int k = N->a; k < N->a + N->n; k++){ int t = B->ix[k]; const float *a=B->v+3*B->f[3*t],*b=B->v+3*B->f[3*t+1],*c=B->v+3*B->f[3*t+2]; float ww[3], d = ptri(P,a,b,c,ww); if (d >= best) continue;
				if (nq){ float e[3],g[3],m[3]; for (int z=0;z<3;z++){e[z]=b[z]-a[z];g[z]=c[z]-a[z];} m[0]=e[1]*g[2]-e[2]*g[1]; m[1]=e[2]*g[0]-e[0]*g[2]; m[2]=e[0]*g[1]-e[1]*g[0]; float l=sqrtf(D(m,m)); if (l < 1e-14f || D(m,(nq+3*i))/l < cosmin) continue; }
				best=d; bt=t; memcpy(bw,ww,12); } }
			else { float da=bd(&B->nd[N->a],P), db=bd(&B->nd[N->b],P); if (da<db){st[sp++]=N->b;st[sp++]=N->a;} else {st[sp++]=N->a;st[sp++]=N->b;} } }
		tri[i]=bt; memcpy(w+3*i,bw,12); dist[i]=sqrtf(best); } }
// first hit along each ray: t (or -1), triangle, weights
void bvh_ray(void *p, const float *o, const float *d, float tmax, int n, float *tt, int *tri, float *w){
	Bvh *B = p;
#pragma omp parallel for schedule(dynamic, 256)
	for (int i = 0; i < n; i++){ const float *O=o+3*i,*R=d+3*i; float inv[3]; for (int k=0;k<3;k++) inv[k]=1/(fabsf(R[k])<1e-12f?1e-12f:R[k]); float best=tmax; int bt=-1; float bu=0,bv=0; int st[128],sp=0; st[sp++]=0;
		while (sp){ Node *N=&B->nd[st[--sp]]; float a=0,b=best; for (int k=0;k<3;k++){ float x=(N->lo[k]-O[k])*inv[k],y=(N->hi[k]-O[k])*inv[k]; if (x>y){float z=x;x=y;y=z;} if (x>a)a=x; if (y<b)b=y; } if (a>b) continue;
			if (!N->n){ st[sp++]=N->a; st[sp++]=N->b; continue; }
			for (int k=N->a;k<N->a+N->n;k++){ int t=B->ix[k]; const float *A=B->v+3*B->f[3*t],*Q=B->v+3*B->f[3*t+1],*C=B->v+3*B->f[3*t+2]; float e[3],g[3],h[3],s[3],q[3]; for (int z=0;z<3;z++){e[z]=Q[z]-A[z];g[z]=C[z]-A[z];s[z]=O[z]-A[z];}
				h[0]=R[1]*g[2]-R[2]*g[1];h[1]=R[2]*g[0]-R[0]*g[2];h[2]=R[0]*g[1]-R[1]*g[0]; float det=D(e,h); if (fabsf(det)<1e-14f) continue; float f=1/det,u=f*D(s,h); if (u<0||u>1) continue;
				q[0]=s[1]*e[2]-s[2]*e[1];q[1]=s[2]*e[0]-s[0]*e[2];q[2]=s[0]*e[1]-s[1]*e[0]; float v=f*D(R,q); if (v<0||u+v>1) continue; float x=f*D(g,q); if (x>1e-6f&&x<best){best=x;bt=t;bu=u;bv=v;} } }
		tt[i]=bt<0?-1:best; tri[i]=bt; w[3*i]=1-bu-bv; w[3*i+1]=bu; w[3*i+2]=bv; } }
// orthographic raster: p = (x px, y px, depth: bigger is nearer); writes tri id and weights per pixel
void raster(const float *p, const int *f, int nf, int W, int H, float *z, int *id, float *w){
	for (int i=0;i<W*H;i++){z[i]=-1e30f;id[i]=-1;}
	for (int t=0;t<nf;t++){ const float *a=p+3*f[3*t],*b=p+3*f[3*t+1],*c=p+3*f[3*t+2]; float ar=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1]); if (fabsf(ar)<1e-12f) continue;
		int x0=(int)floorf(fminf(a[0],fminf(b[0],c[0]))),x1=(int)ceilf(fmaxf(a[0],fmaxf(b[0],c[0]))),y0=(int)floorf(fminf(a[1],fminf(b[1],c[1]))),y1=(int)ceilf(fmaxf(a[1],fmaxf(b[1],c[1]))); if(x0<0)x0=0;if(y0<0)y0=0;if(x1>W-1)x1=W-1;if(y1>H-1)y1=H-1;
		for (int y=y0;y<=y1;y++) for (int x=x0;x<=x1;x++){ float X=x+.5f,Y=y+.5f; float u=((b[0]-X)*(c[1]-Y)-(c[0]-X)*(b[1]-Y))/ar, v=((c[0]-X)*(a[1]-Y)-(a[0]-X)*(c[1]-Y))/ar, q=1-u-v; if(u<-1e-5f||v<-1e-5f||q<-1e-5f) continue; float d=u*a[2]+v*b[2]+q*c[2]; int i=y*W+x; if(d>z[i]){z[i]=d;id[i]=t;w[3*i]=u;w[3*i+1]=v;w[3*i+2]=q;} } } }
// Edge collapse onto existing vertices (quadric error): every attribute, face shape and weight of the vertices that stay is untouched.
// v: nv split vertices, wl: welded id of each, imp: importance (bigger = kept longer), f: triangles (edited in place). Returns the new triangle count.
typedef struct { double c; int u, v, su, sv; } H; 
static H *hp; static int hn, hc;
static void hpush(H x){ if (hn == hc){ hc *= 2; hp = realloc(hp, hc * sizeof(H)); } int i = hn++; while (i && hp[(i-1)/2].c > x.c){ hp[i] = hp[(i-1)/2]; i = (i-1)/2; } hp[i] = x; }
static H hpop(void){ H r = hp[0], x = hp[--hn]; int i = 0; for(;;){ int c = 2*i+1; if (c >= hn) break; if (c+1 < hn && hp[c+1].c < hp[c].c) c++; if (hp[c].c >= x.c) break; hp[i] = hp[c]; i = c; } hp[i] = x; return r; }
typedef struct { int *t; int n, cap; } Vl;
static void vadd(Vl *l, int t){ if (l->n == l->cap){ l->cap = l->cap ? l->cap*2 : 8; l->t = realloc(l->t, l->cap*4); } l->t[l->n++] = t; }
static void qadd(double *q, const double *n, double d, double w){ double a[4]={n[0],n[1],n[2],d}; int k=0; for(int i=0;i<4;i++)for(int j=i;j<4;j++)q[k++]+=w*a[i]*a[j]; }
static double qev(const double *q, const double *p){ double a[4]={p[0],p[1],p[2],1},s=0; int k=0; for(int i=0;i<4;i++)for(int j=i;j<4;j++){s+=(i==j?1:2)*q[k++]*a[i]*a[j];} return s; }
static void fnorm(const double *a,const double *b,const double *c,double *n){ double e[3],g[3]; for(int k=0;k<3;k++){e[k]=b[k]-a[k];g[k]=c[k]-a[k];} n[0]=e[1]*g[2]-e[2]*g[1];n[1]=e[2]*g[0]-e[0]*g[2];n[2]=e[0]*g[1]-e[1]*g[0]; }
int decimate(const float *vf, const int *wl, const float *imp, int nv, int nw, int *f, int nf, int target, double maxcost){
	double *P=malloc(sizeof(double)*3*nw),*Q=calloc(nw*10,sizeof(double)),*I=malloc(sizeof(double)*nw); Vl *vt=calloc(nw,sizeof(Vl)); int *st=calloc(nw,4); char *dead=calloc(nf,1); int *W=malloc(nf*12);
	for(int i=0;i<nw;i++) I[i]=1;
	for(int i=0;i<nv;i++){ for(int k=0;k<3;k++)P[3*wl[i]+k]=vf[3*i+k]; if(imp[i]>I[wl[i]])I[wl[i]]=imp[i]; }
	int live=0; for(int t=0;t<nf;t++){ for(int k=0;k<3;k++)W[3*t+k]=wl[f[3*t+k]]; if(W[3*t]==W[3*t+1]||W[3*t+1]==W[3*t+2]||W[3*t]==W[3*t+2]){dead[t]=1;continue;} live++; for(int k=0;k<3;k++)vadd(&vt[W[3*t+k]],t); }
	char *bd=calloc(nw,1);
	for(int t=0;t<nf;t++) if(!dead[t]){ double n[3]; fnorm(P+3*W[3*t],P+3*W[3*t+1],P+3*W[3*t+2],n); double l=sqrt(D(n,n)); if(l<1e-16)continue; for(int k=0;k<3;k++)n[k]/=l; double d=-D(n,(P+3*W[3*t])); for(int k=0;k<3;k++)qadd(Q+10*W[3*t+k],n,d,l*.5);
		for(int k=0;k<3;k++){ int a=W[3*t+k],b=W[3*t+(k+1)%3],o=0,sm=0; for(int z=0;z<vt[a].n;z++){int s=vt[a].t[z]; if(s==t)continue; for(int y=0;y<3;y++) if(W[3*s+y]==a) for(int x=0;x<3;x++) if(W[3*s+x]==b){o++; if(f[3*s+y]==f[3*t+k]&&f[3*s+x]==f[3*t+(k+1)%3])sm=1;} }
			if(!o||!sm){ if(!o){bd[a]=bd[b]=1;} double e[3],m[3]; for(int z=0;z<3;z++)e[z]=P[3*b+z]-P[3*a+z]; m[0]=e[1]*n[2]-e[2]*n[1];m[1]=e[2]*n[0]-e[0]*n[2];m[2]=e[0]*n[1]-e[1]*n[0]; double q=sqrt(D(m,m)); if(q>1e-16){for(int z=0;z<3;z++)m[z]/=q; double dd=-D(m,(P+3*a)); double w=D(e,e)*(o?1.:3.); qadd(Q+10*a,m,dd,w);qadd(Q+10*b,m,dd,w);} } } }
	hc=1<<16; hp=malloc(hc*sizeof(H)); hn=0;
#define COST(u,v) ((qev(Q+10*(u),P+3*(v)) + 1e-5*pow((P[3*(u)]-P[3*(v)])*(P[3*(u)]-P[3*(v)])+(P[3*(u)+1]-P[3*(v)+1])*(P[3*(u)+1]-P[3*(v)+1])+(P[3*(u)+2]-P[3*(v)+2])*(P[3*(u)+2]-P[3*(v)+2]),2))*I[u]*I[u])
	for(int t=0;t<nf;t++) if(!dead[t]) for(int k=0;k<3;k++){int a=W[3*t+k],b=W[3*t+(k+1)%3]; H x={COST(a,b),a,b,0,0}; hpush(x); H y={COST(b,a),b,a,0,0}; hpush(y);}
	int *mk=calloc(nw,4),mc=0;
	while(live>target&&hn){ H h=hpop(); int u=h.u,v=h.v; if(h.su!=st[u]||h.sv!=st[v]||st[u]<0||st[v]<0)continue; if(h.c>maxcost)break;
		int sh=0,ok=1; mc++; for(int z=0;z<vt[v].n;z++){int s=vt[v].t[z]; if(!dead[s])for(int k=0;k<3;k++)mk[W[3*s+k]]=mc;}
		int mc2=0; int cn[64]; for(int z=0;z<vt[u].n&&ok;z++){int s=vt[u].t[z]; if(dead[s])continue; int hv=0; for(int k=0;k<3;k++)if(W[3*s+k]==v)hv=1; if(hv)sh++; for(int k=0;k<3;k++){int a=W[3*s+k]; if(a!=u&&a!=v&&mk[a]==mc){int q=0;while(q<mc2&&cn[q]!=a)q++; if(q==mc2){if(mc2>60){ok=0;break;}cn[mc2++]=a;}}} }
		if(!ok||!sh||mc2!=sh||(bd[u]&&(!bd[v]||sh!=1)))continue;
		int wu[16],wv[16],nwu=0; // wedge map
		for(int z=0;z<vt[u].n&&ok;z++){int s=vt[u].t[z]; if(dead[s])continue; int a=-1,b=-1; for(int k=0;k<3;k++){if(W[3*s+k]==u)a=f[3*s+k]; if(W[3*s+k]==v)b=f[3*s+k];} int q=0;while(q<nwu&&wu[q]!=a)q++; if(q==nwu){if(nwu>14){ok=0;break;}wu[nwu]=a;wv[nwu++]=-1;} if(b>=0){if(wv[q]<0)wv[q]=b; else if(wv[q]!=b)ok=0;} }
		for(int q=0;q<nwu;q++)if(wv[q]<0)ok=0; if(!ok)continue;
		for(int z=0;z<vt[u].n&&ok;z++){int s=vt[u].t[z]; if(dead[s])continue; int hv=0; const double *p[3],*q[3]; for(int k=0;k<3;k++){if(W[3*s+k]==v)hv=1; p[k]=P+3*W[3*s+k]; q[k]=W[3*s+k]==u?P+3*v:p[k];} if(hv)continue; double n0[3],n1[3]; fnorm(p[0],p[1],p[2],n0);fnorm(q[0],q[1],q[2],n1); double l0=sqrt(D(n0,n0)),l1=sqrt(D(n1,n1)); if(l1<1e-14||(l0>1e-14&&D(n0,n1)/(l0*l1)<.45)){ok=0;break;}
			double lm=0; for(int k=0;k<3;k++){double e2=0;for(int c=0;c<3;c++){double dd=q[k][c]-q[(k+1)%3][c];e2+=dd*dd;} if(e2>lm)lm=e2;} if(l1/lm<.04&&l1/lm<.5*l0/lm)ok=0; }
		if(!ok)continue;
		for(int z=0;z<vt[u].n;z++){int s=vt[u].t[z]; if(dead[s])continue; int hv=0; for(int k=0;k<3;k++)if(W[3*s+k]==v)hv=1; if(hv){dead[s]=1;live--;continue;} for(int k=0;k<3;k++)if(W[3*s+k]==u){W[3*s+k]=v; for(int q=0;q<nwu;q++)if(wu[q]==f[3*s+k]){f[3*s+k]=wv[q];break;}} vadd(&vt[v],s); }
		st[u]=-1; for(int k=0;k<10;k++)Q[10*v+k]+=Q[10*u+k]; int m=0; for(int z=0;z<vt[v].n;z++)if(!dead[vt[v].t[z]])vt[v].t[m++]=vt[v].t[z]; vt[v].n=m; st[v]++;
		for(int z=0;z<vt[v].n;z++){int s=vt[v].t[z]; for(int k=0;k<3;k++){int a=W[3*s+k]; if(a!=v){H x={COST(v,a),v,a,st[v],st[a]};hpush(x);H y={COST(a,v),a,v,st[a],st[v]};hpush(y);}}}
	}
	int o=0; for(int t=0;t<nf;t++)if(!dead[t]){for(int k=0;k<3;k++)f[3*o+k]=f[3*t+k];o++;}
	for(int i=0;i<nw;i++)free(vt[i].t); free(P);free(Q);free(I);free(vt);free(st);free(dead);free(W);free(bd);free(hp);free(mk); return o; }
