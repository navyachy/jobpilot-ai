import { redirect } from "next/navigation";

import { currentEmail } from "@/lib/supabase/server";

import ApplicationDetailView from "./ApplicationDetailView";

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const email = await currentEmail();
  if (email === null) {
    redirect("/login");
  }
  return <ApplicationDetailView email={email} applicationId={id} />;
}