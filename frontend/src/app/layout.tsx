import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Knowbase — Your knowledge, connected",
  description: "A focused workspace for your documents and knowledge.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
