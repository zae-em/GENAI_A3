import type { Metadata } from "next";
import "./review.css";

export const metadata: Metadata = {
  title: "Anchor · One review at a time",
  description: "Private mobile review cards for Musa, Abdullah and Zaeem.",
  referrer: "no-referrer",
  icons: {
    icon: "/favicon.svg",
    shortcut: "/favicon.svg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
