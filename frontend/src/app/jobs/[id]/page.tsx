import { redirect } from "next/navigation";

import { currentEmail } from "@/lib/supabase/server";

import JobDetailView from "./JobDetailView";

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const email = await currentEmail();
  if (email === null) {
    redirect("/login");
  }
  return <JobDetailView email={email} jobId={id} />;
}