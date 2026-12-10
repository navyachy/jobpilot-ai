import { redirect } from "next/navigation";

import { currentEmail } from "@/lib/supabase/server";

import ProfileView from "./ProfileView";

export default async function Page() {
  const email = await currentEmail();
  if (email === null) {
    redirect("/login");
  }
  return <ProfileView email={email} />;
}