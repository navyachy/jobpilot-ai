import { redirect } from "next/navigation";

import { currentEmail } from "@/lib/supabase/server";

import ApplicationsView from "./ApplicationsView";

export default async function Page() {
  const email = await currentEmail();
  if (email === null) {
    redirect("/login");
  }
  return <ApplicationsView email={email} />;
}