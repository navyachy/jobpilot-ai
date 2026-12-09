import { redirect } from "next/navigation";

import { createClient } from "@/lib/supabase/server";

import ApplicationDetailView from "./ApplicationDetailView";

export default async function ApplicationPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) {
    redirect("/login");
  }
  return <ApplicationDetailView email={user.email ?? ""} applicationId={id} />;
}