// A loft between three cubic rails. Coordinates refer to the plane at z=0.
// The same samples feed the first-paint SVG and the perspective WebGL mesh.
export const W=1440, H=900, eye=1900;
export const count=61;
export const selected=44;
type Point = [number,number];
// Each rail turns back through the inside of the curl. The long open ends
// are outside the camera frame even at the extremes of pointer rotation.
const rails:Point[][]=[
  [[-130,733],[115,850],[195,410],[465,564],
   [741,721],[1150,963],[1372,408],
   [1550,-37],[1020,87],[929,410],
   [837,737],[1250,890],[1600,489]],
  [[-130,460],[100,459],[310,966],[648,721],
   [1020,452],[1202,676],[1300,355],
   [1392,105],[1010,238],[974,397],
   [914,725],[1329,629],[1610,272]],
  [[-130,530],[213,599],[318,864],[606,719],
   [956,543],[971,138],[1240,145],
   [1428,150],[1125,337],[1128,435],
   [1133,598],[1439,277],[1600,228]],
];
export const mix=(a:number,b:number,t:number)=>a+(b-a)*t;
export function ease(x:number,from:number,to:number){
  const t=Math.max(0,Math.min(1,(x-from)/(to-from)));
  return t*t*(3-2*t);
}

function cubic(rail:Point[],t:number,axis:number) {
  const phase = t*4;
  const i=Math.min(3,Math.floor(phase));
  const f=phase-i, g=1-f;
  const n=i*3;
  return g**3*rail[n][axis]+3*g*g*f*rail[n+1][axis]+3*g*f*f*rail[n+2][axis]+f**3*rail[n+3][axis];
}

export type Vertex={x:number;y:number;z:number;u:number;v:number};
export function vertex(u:number,row:number):Vertex {
  const v=row/(count-1);
  const t=v+.018*Math.sin(v*Math.PI*2);
  const interp=(axis:number)=>mix(mix(cubic(rails[0],u,axis),cubic(rails[1],u,axis),t),
    mix(cubic(rails[1],u,axis),cubic(rails[2],u,axis),t),t);
  const z=(t-.5)*385+Math.sin(u*Math.PI*3+t*1.7)*175;
  const depth=1-z/eye;
  return {x:(interp(0)-W/2)*depth,y:(H/2-interp(1))*depth,z,u,v};
}

export type Motion = {bend:number; unroll:number; dock:number; pitch:number; yaw:number; lineY:number; left:number; right:number};

export function deform(point:Vertex,m:Motion) {
  const {x,y,z,u,v}=point;
  const pathX=mix(-70,W+70,u);
  const spacing=(v-.5)*.34+.014*Math.sin(2*Math.PI*v);
  const pathY=H*(-.185+spacing)+56*Math.sin(u*5)*Math.sin(m.unroll*Math.PI);
  const x0=x + Math.sin(u*Math.PI)*m.bend*120*(v-.5);
  const y0=y + m.bend*(80*Math.sin(u*2*Math.PI)-90*(v-.5)-38);
  const flatX=mix(m.left,m.right,u);
  return [
    mix(mix(x0,pathX-W/2,m.unroll),flatX-W/2,m.dock),
    mix(mix(y0,pathY,m.unroll),H/2-m.lineY,m.dock),
    z*(1-m.unroll)
  ] as const;
}

export function stillPath(row:number,samples=128) {
  let d="";
  for(let i=0;i<=samples;i++){
    const p=vertex(i/samples,row);
    const k=eye/(eye-p.z);
    d+=(i?"L":"M")+(W/2+p.x*k).toFixed(1)+" "+(H/2-p.y*k).toFixed(1);
  }
  return d;
}

export function ribsPath() {
  let d="";
  for(let i=1;i<64;i++){
    for(let j=0;j<count;j+=2) {
      const p=vertex(i/64,j), k=eye/(eye-p.z);
      d+= (j?"L":"M")+(W/2+p.x*k).toFixed(1)+" "+(H/2-p.y*k).toFixed(1);
    }
  }
  return d;
}
