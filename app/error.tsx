"use client";
import {Brand} from "./Brand";
export default function ErrorPage({retry}:{retry:()=>void}) {
  return <main className="notice"><Brand/><h1>The workspace couldn’t load.</h1><button className="action" onClick={retry}>Reload the workspace</button></main>;
}
