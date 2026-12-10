import { redirect } from "next/navigation";

import { currentEmail } from "@/lib/supabase/server";

import DashboardView from "./DashboardView";

export default async function Page() {
  const email = await currentEmail();
  if (email === null) {
    redirect("/login");
  }
  return <DashboardView email={email} />;
}