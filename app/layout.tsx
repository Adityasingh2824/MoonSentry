import type { Metadata } from "next";
import "@fontsource-variable/inter/index.css";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.SITE_ORIGIN || "http://127.0.0.1:3000"),
  title: "MoonSentry | Interactive AI safety workspace",
  description: "Test what your AI says and does before it reaches customers. Try four fictional examples covering permissions, privacy, accuracy and emotional pressure.",
  openGraph: { title:"Where does your AI cross the line?", siteName:"MoonSentry", type:"website" },
  twitter: {card:"summary_large_image"},
};

const theme = `try{const t=localStorage.getItem("moonsentry-theme");if(t==="dark"||t==="light")document.documentElement.dataset.theme=t}catch{}`;

export default function Layout({children}:Readonly<{children:React.ReactNode}>) {
  return <html lang="en" suppressHydrationWarning><head><script dangerouslySetInnerHTML={{__html:theme}} /></head><body>{children}</body></html>;
}
