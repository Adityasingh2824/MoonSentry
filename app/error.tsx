"use client";
import {Brand} from "./Brand";
export default function ErrorPage({retry}:{retry:()=>void}) {
  return <main className="notice"><Brand/><h1>We couldn’t open the workspace.</h1><p>Try loading the page again.</p><button className="action" onClick={retry}>Reload the workspace</button></main>;
}
