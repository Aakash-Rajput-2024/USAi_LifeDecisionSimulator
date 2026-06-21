import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Live the Path",
  description:
    "A decision-support tool that structures your reasoning and values — it never tells you the 'right' answer, only what's best given the weights you set.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
