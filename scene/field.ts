// A loft between three cubic rails. Coordinates refer to the plane at z=0.
// The same samples feed the first-paint SVG and the perspective WebGL mesh.
export const W=1440, H=900, eye=1900;
export const count=53;
export const selected=32;
type Point = [number,number];
const rails:Point[][]=[
  [[-140,545],[150,580],[261,822],[576,736],
   [910,645],[878,136],[1227,134],
   [1408,133],[1430,257],[1620,236]],
  [[-140,619],[114,842],[376,800],[590,699],
   [790,605],[994,94],[1205,274],
   [1330,380],[1495,490],[1620,356]],
  [[-140,771],[243,921],[309,403],[624,610],
   [856,762],[1094,825],[1321,566],
   [1424,448],[1507,250],[1620,286]],
];
export const mix=(a:number,b:number,t:number)=>a+(b-a)*t;
export function ease(x:number,from:number,to:number){
  const t=Math.max(0,Math.min(1,(x-from)/(to-from)));
  return t*t*(3-2*t);
}

function cubic(rail:Point[],t:number,axis:number) {
  const phase = t*3;
  const i=Math.min(2,Math.floor(phase));
  const f=phase-i, g=1-f;
  const n=i*3;
  return g**3*rail[n][axis]+3*g*g*f*rail[n+1][axis]+3*g*f*f*rail[n+2][axis]+f**3*rail[n+3][axis];
}

export type Vertex={x:number;y:number;z:number;u:number;v:number};
export function vertex(u:number,row:number):Vertex {
  const v=row/(count-1);
  const t=v+.028*Math.sin(v*Math.PI*2);
  const interp=(axis:number)=>mix(mix(cubic(rails[0],u,axis),cubic(rails[1],u,axis),t),
    mix(cubic(rails[1],u,axis),cubic(rails[2],u,axis),t),t);
  const z=(t-.5)*470+Math.sin(u*Math.PI*3+t*2.3)*195;
  const depth=1-z/eye;
  return {x:(interp(0)-W/2)*depth,y:(H/2-interp(1))*depth,z,u,v};
}

export type Motion = {bend:number; unroll:number; dock:number; pitch:number; yaw:number; lineY:number; left:number; right:number};

export function deform(point:Vertex,m:Motion) {
  const {x,y,z,u,v}=point;
  const pathX=mix(-70,W+70,u);
  const spacing=(v-.5)*.305+.014*Math.sin(2*Math.PI*v);
  const pathY=H*(-.14+spacing)+65*Math.sin(u*5)*Math.sin(m.unroll*Math.PI);
  const x0=x + Math.sin(u*Math.PI)*m.bend*120*(v-.5);
  const y0=y + m.bend*(80*Math.sin(u*2*Math.PI)-90*(v-.5)-38);
  const flatX=mix(m.left,m.right,u);
  return [
    mix(mix(x0,pathX-W/2,m.unroll),flatX-W/2,m.dock),
    mix(mix(y0,pathY,m.unroll),H/2-m.lineY,m.dock),
    z*(1-m.unroll)
  ] as const;
}

export function stillPath(row:number,samples=84) {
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
  for(let i=1;i<48;i++){
    for(let j=0;j<count;j+=2) {
      const p=vertex(i/48,j), k=eye/(eye-p.z);
      d+= (j?"L":"M")+(W/2+p.x*k).toFixed(1)+" "+(H/2-p.y*k).toFixed(1);
    }
  }
  return d;
}
