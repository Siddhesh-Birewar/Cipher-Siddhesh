import type { Metadata } from "next";
import {
  Instrument_Sans,
  Inter,
  JetBrains_Mono,
  Noto_Sans_Bengali,
  Noto_Sans_Devanagari,
  Noto_Sans_Gujarati,
  Noto_Sans_Gurmukhi,
  Noto_Sans_Kannada,
  Noto_Sans_Malayalam,
  Noto_Sans_Tamil,
  Noto_Sans_Telugu,
  Noto_Nastaliq_Urdu,
} from "next/font/google";
import "./globals.css";

const instrumentSans = Instrument_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-display",
});

const inter = Inter({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-sans",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["400", "500"],
  variable: "--font-mono",
});

const notoDevanagari = Noto_Sans_Devanagari({
  subsets: ["devanagari"],
  weight: ["400", "500", "600"],
  variable: "--font-devanagari",
});
const notoTamil = Noto_Sans_Tamil({
  subsets: ["tamil"],
  weight: ["400", "500"],
  variable: "--font-tamil",
});
const notoTelugu = Noto_Sans_Telugu({
  subsets: ["telugu"],
  weight: ["400", "500"],
  variable: "--font-telugu",
});
const notoBengali = Noto_Sans_Bengali({
  subsets: ["bengali"],
  weight: ["400", "500"],
  variable: "--font-bengali",
});
const notoGujarati = Noto_Sans_Gujarati({
  subsets: ["gujarati"],
  weight: ["400", "500"],
  variable: "--font-gujarati",
});
const notoKannada = Noto_Sans_Kannada({
  subsets: ["kannada"],
  weight: ["400", "500"],
  variable: "--font-kannada",
});
const notoMalayalam = Noto_Sans_Malayalam({
  subsets: ["malayalam"],
  weight: ["400", "500"],
  variable: "--font-malayalam",
});
const notoGurmukhi = Noto_Sans_Gurmukhi({
  subsets: ["gurmukhi"],
  weight: ["400", "500"],
  variable: "--font-gurmukhi",
});
const notoUrdu = Noto_Nastaliq_Urdu({
  subsets: ["arabic"],
  weight: ["400", "500"],
  variable: "--font-urdu",
});

export const metadata: Metadata = {
  title: "CIPHER — Citizen Grievance Intake",
  description:
    "CIPHER Citizen Grievance Intake Portal (Sample Testing Environment)",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const fontVars = [
    instrumentSans.variable,
    inter.variable,
    jetbrainsMono.variable,
    notoDevanagari.variable,
    notoTamil.variable,
    notoTelugu.variable,
    notoBengali.variable,
    notoGujarati.variable,
    notoKannada.variable,
    notoMalayalam.variable,
    notoGurmukhi.variable,
    notoUrdu.variable,
  ].join(" ");

  return (
    <html lang="en" className={fontVars}>
      <body className="min-h-screen bg-[#FFFFFF] text-[#141414] antialiased selection:bg-[#DDE3FF] selection:text-[#1B1A33]">
        {children}
      </body>
    </html>
  );
}
