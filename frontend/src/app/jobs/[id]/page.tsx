import { redirect } from "next/navigation";

import { createClient } from "@/lib/supabase/server";

import JobDetailView from "./JobDetailView";

export default async function JobPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) {
    redirect("/login");
  }
  return <JobDetailView email={user.email ?? ""} jobId={id} />;
}