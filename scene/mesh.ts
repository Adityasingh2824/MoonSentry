import { BufferGeometry, Float32BufferAttribute, LineBasicMaterial, LineSegments, PerspectiveCamera,
  Scene, Vector3, WebGLRenderer, DynamicDrawUsage } from "three";
import { count,deform,eye,H,W,vertex,type Motion } from "./field";

export function createMesh(canvas:HTMLCanvasElement,gl:WebGL2RenderingContext) {
  const renderer = new WebGLRenderer({canvas,context:gl,antialias:true,alpha:true});
  const camera = new PerspectiveCamera(2*Math.atan(H/(2*eye))*180/Math.PI,W/H,10,5000);
  camera.position.z=eye;
  camera.updateMatrixWorld();
  const scene=new Scene();
  const samples=192;
  const points = Array.from({length:count*(samples+1)},(_,i)=>vertex(i%(samples+1)/samples,Math.floor(i/(samples+1))));
  const data=new Float32BufferAttribute(new Float32Array(points.length*3),3).setUsage(DynamicDrawUsage);
  const contours:number[]=[],sparse:number[]=[],ribs:number[]=[];
  for(let i=0;i<points.length;i++){
    const j=i%(samples+1);
    if(j) {
      contours.push(i-1,i);
      if(Math.floor(i/(samples+1))%2===0)sparse.push(i-1,i);
    }
    if(i>=samples+1 && j%(samples/64)===0) ribs.push(i-samples-1,i);
  }
  function segments(indices:number[]){
    const geo=new BufferGeometry();
    geo.setAttribute("position",data);
    geo.setIndex(indices);
    const lines=new LineSegments(geo,new LineBasicMaterial({transparent:true,depthWrite:false}));
    lines.frustumCulled=false;
    scene.add(lines);
    return lines;
  }
  // Interleave rows so shorter draw ranges keep an even spread across the surface.
  const ranked=Array.from({length:count},(_,i)=>i).sort((a,b)=>(b&-b || 128)-(a&-a || 128));
  const ordered=ranked.flatMap(row=>contours.slice(row*samples*2,(row+1)*samples*2));
  const warp=segments(ordered), weft=segments(ribs),mobile=segments(sparse);
  const probe=new Vector3();
  let ratio=1;
  return {
    resize(width:number,height:number) {
      mobile.visible=width<=760;
      warp.visible=!mobile.visible;
      ratio=mobile.visible?1.5:Math.min(2,Math.max(1.5,window.devicePixelRatio));
      if(canvas.width===Math.floor(width*ratio) && canvas.height===Math.floor(height*ratio))return;
      renderer.setPixelRatio(ratio);
      renderer.setSize(width,height,false);
    },
    render(m:Motion,dark:boolean){
      scene.rotation.set(m.pitch,m.yaw,0,"YXZ");
      const ink=dark?0xf3f3f1:0x101113;
      warp.material.color.setHex(ink);
      mobile.material.color.setHex(ink);
      mobile.material.opacity=.86;
      weft.material.color.setHex(ink);
      warp.material.opacity=.95*(1-.7*m.unroll);
      // Merge neighboring curves progressively as their projected spacing shrinks.
      const stride=m.dock>.96?32:m.dock>.9?16:m.dock>.8?8:m.dock>.65?4:m.dock>.4?2:1;
      warp.geometry.setDrawRange(0,Math.ceil(count/stride)*samples*2);
      weft.material.opacity=(mobile.visible?.17:.32)*(1-m.unroll);
      weft.visible=m.unroll<1;
      points.forEach((p,i)=>{
        const [x,y,z]=deform(p,m);
        data.setXYZ(i,x,y,z);
      });
      data.needsUpdate=true;
      renderer.render(scene,camera);
    },
    project(u:number,row:number,m:Motion){
      const [x,y,z]=deform(vertex(u,row),m);
      probe.set(x,y,z).applyMatrix4(scene.matrixWorld).project(camera);
      return [(probe.x+1)*W/2,(1-probe.y)*H/2];
    },
    dispose(){
      [warp,weft,mobile].forEach(mesh=>{mesh.geometry.dispose();mesh.material.dispose();});
      renderer.dispose();
    }
  };
}
