import { redirect } from "next/navigation";

import { createClient } from "@/lib/supabase/server";

import ApplicationsView from "./ApplicationsView";

export default async function ApplicationsPage() {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) {
    redirect("/login");
  }
  return <ApplicationsView email={user.email ?? ""} />;
}