import {Brand} from "./Brand";
import Link from "next/link";
export default function Missing() {
  return <main className="notice"><Brand/><h1>We couldn’t find that page.</h1><Link className="action" href="/">Return to MoonSentry</Link></main>;
}
