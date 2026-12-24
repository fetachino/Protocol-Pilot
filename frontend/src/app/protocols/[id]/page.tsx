import type { Metadata } from "next";

import Workspace from "@/components/Workspace";

// The site is a static export. Pre-build enough protocol ids for a demo
// session (the seed uses ids 1 to 4 and new uploads continue from there).
export function generateStaticParams() {
  return Array.from({ length: 60 }, (_, index) => ({ id: String(index + 1) }));
}

export const dynamicParams = false;

export async function generateMetadata({
  params,
}: {
  params: Promise<{ id: string }>;
}): Promise<Metadata> {
  const { id } = await params;
  return { title: `Protocol ${id} workspace` };
}

export default async function ProtocolPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Workspace key={id} protocolId={Number(id)} />;
}
