import type { Metadata } from "next";
import Nav from "@/components/Nav";
import "./globals.css";

export const metadata: Metadata = {
  title: "JobRadar: Canadian tech job market analytics",
  description: "Which skills Canadian tech employers want, what they pay, and how well your resume matches.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Nav />
        <main>{children}</main>
        <footer>
          Built by Shashwat Tank with Next.js, FastAPI, PostgreSQL and scikit-learn.{" "}
          <a href="https://github.com/Shashwat-tank/jobradar" style={{ textDecoration: "underline" }}>
            Source on GitHub
          </a>
        </footer>
      </body>
    </html>
  );
}
