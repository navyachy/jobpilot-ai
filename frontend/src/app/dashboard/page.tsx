import { redirect } from "next/navigation";

import { createClient } from "@/lib/supabase/server";

import DashboardView from "./DashboardView";

export default async function DashboardPage() {
    const supabase = await createClient();
    const {
        data: { user },
    } = await supabase.auth.getUser();
    if (!user) {
        redirect("/login");
    }
    return <DashboardView email={user.email ?? ""} />;
}