import type { Metadata } from "next";
import type { ReactNode } from "react";

import "./globals.css";
import { Providers } from "./providers";


export const metadata: Metadata = {
  title: "AI Stack Architect · 架构工作台",
  description: "面向企业 RAG 与 Agent 方案设计的可追踪架构工作台。",
};


export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="zh-CN">
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
