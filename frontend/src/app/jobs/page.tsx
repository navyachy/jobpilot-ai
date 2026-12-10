import { redirect } from "next/navigation";

import { currentEmail } from "@/lib/supabase/server";

import JobsView from "./JobsView";

export default async function Page() {
  const email = await currentEmail();
  if (email === null) {
    redirect("/login");
  }
  return <JobsView email={email} />;
}