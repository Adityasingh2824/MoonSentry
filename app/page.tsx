import { Navigation } from "./Navigation";
import { Workspace } from "./Workspace";
import { Brief } from "./Workflow";
import { Brand } from "./Brand";
import { count, ribsPath, stillPath } from "../scene/field";

function Still(){
  return <svg viewBox="0 0 1440 900" aria-hidden="true" preserveAspectRatio="none" fill="none" stroke="currentColor" strokeWidth="1" data-still>
    <path opacity=".22" d={ribsPath()} vectorEffect="non-scaling-stroke"/>
    {Array.from({length:count},(_,i)=><path key={i} opacity=".76" vectorEffect="non-scaling-stroke" d={stillPath(i)}/>)}
  </svg>;
}

export default function Home() {
  return <div id="top">
    <Navigation/>
    <main>
      <Workspace still={<Still/>}/>
      <Brief/>
    </main>
    <footer><Brand/><a href="#examples">Examples</a><a href="#how-it-works">How it works</a><a href="#pressure">AI manipulation</a><a href="#top">Back to top</a></footer>
  </div>;
}
