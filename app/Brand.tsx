import Image from "next/image";
import Link from "next/link";
import crescent from "../moonsentry-assets/MoonSentry-Final.png";

export function Brand() {
  return <Link prefetch={false} className="brand" href="/#top" aria-label="MoonSentry home">
    <Image loading="eager" alt="" sizes="52px" src={crescent} />MoonSentry
  </Link>;
}
