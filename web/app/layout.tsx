import type { Metadata } from "next";
import { DM_Serif_Display, Manrope } from "next/font/google";
import "./globals.css";
import Navbar from "@/components/Navbar";

const manrope = Manrope({ subsets: ["latin"], variable: "--font-manrope" });
const dmSerif = DM_Serif_Display({
  subsets: ["latin"],
  weight: "400",
  variable: "--font-dm-serif"
});

export const metadata: Metadata = {
  title: "Tender Intelligence Studio",
  description: "Upload tenders, run selected analyses, preview outputs, and chat with document context"
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className={`${manrope.variable} ${dmSerif.variable} font-sans`}>
        <Navbar />
        {children}
      </body>
    </html>
  );
}
