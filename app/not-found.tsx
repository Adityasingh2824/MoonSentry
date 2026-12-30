import {Brand} from "./Brand";
import Link from "next/link";
export default function Missing() {
  return <main className="notice"><Brand/><h1>This page isn’t available.</h1><p>Check the address or return to the safety examples.</p><Link className="action" href="/">Return to MoonSentry</Link></main>;
}
