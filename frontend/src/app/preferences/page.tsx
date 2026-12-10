import { redirect } from "next/navigation";

import { currentEmail } from "@/lib/supabase/server";

import PreferencesView from "./PreferencesView";

export default async function Page() {
  const email = await currentEmail();
  if (email === null) {
    redirect("/login");
  }
  return <PreferencesView email={email} />;
}