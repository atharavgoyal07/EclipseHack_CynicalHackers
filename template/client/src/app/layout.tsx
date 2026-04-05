import type { Metadata } from "next";
import { Inter, Space_Grotesk } from "next/font/google";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  variable: "--font-space-grotesk",
  display: "swap",
});

export const metadata: Metadata = {
  title: "RailVoice — AI Railway Assistant",
  description:
    "Real-time voice-powered Indian Railways assistant. Check PNR status, search trains, book tickets — all by voice. Powered by fine-tuned SLMs via Oumi.",
  keywords: [
    "Indian Railways",
    "voice assistant",
    "PNR status",
    "train booking",
    "IRCTC",
    "SLM",
    "Oumi",
    "Eclipse 6.0"
  ],
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className={`${inter.variable} ${spaceGrotesk.variable}`}>
        {children}
      </body>
    </html>
  );
}