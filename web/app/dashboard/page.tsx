import { redirect } from "next/navigation";

// An older address: there is no sign-in any more, so it goes to the page that asks which side you want.
export default function Dashboard() {
  redirect("/login");
}
