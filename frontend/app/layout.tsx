import type {Metadata} from "next";
import "./globals.css";
export const metadata:Metadata={title:"PharmaChange AI | Change intelligence",description:"AI-assisted regulatory change readiness for pharmaceutical operations."};
export default function RootLayout({children}:{children:React.ReactNode}){return <html lang="en"><body>{children}</body></html>}
