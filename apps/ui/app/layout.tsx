import "./globals.css";
import type { Metadata } from "next";
import Script from "next/script";
import { cn } from "../lib/utils";

export const metadata: Metadata = {
  title: "RAG Local UI",
  description: "Local RAG Chat streaming via SSE to FastAPI",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={cn("min-h-screen bg-background text-foreground antialiased")}>
        <Script id="theme-init" strategy="beforeInteractive">
          {`(function(){
            try {
              var d = document.documentElement;
              var s = localStorage.getItem('theme');
              if (s === 'dark') {
                d.classList.add('dark');
              } else if (!s) {
                if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
                  d.classList.add('dark');
                }
              }
            } catch (e) {}
          })();`}
        </Script>
        <div className="grid min-h-screen grid-cols-1 md:grid-cols-[240px_1fr]">
          <aside className="hidden md:block border-r bg-card">
            <div className="p-4 font-semibold">RAG Local</div>
            <nav className="px-2 pb-4 space-y-1 text-sm">
              {/* TODO: add navigation items (History, Uploads, Settings) */}
              <div className="px-2 py-1.5 rounded hover:bg-muted/50 cursor-default text-muted-foreground">
                Sidebar
              </div>
            </nav>
          </aside>

          <div className="flex flex-col">
            <header className="border-b bg-background">
              <div className="flex items-center justify-between px-4 py-3">
                <div className="font-medium">RAG Local UI</div>
                {/* TODO: add header actions (theme toggle, settings) */}
                <div className="text-xs text-muted-foreground">v0.1.0</div>
              </div>
            </header>

            <main className="px-4 py-4">{children}</main>
          </div>
        </div>
      </body>
    </html>
  );
}
