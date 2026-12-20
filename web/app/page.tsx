import { Doors } from "@/components/landing/Doors";
import { Hero } from "@/components/landing/Hero";
import { Process } from "@/components/landing/Process";
import { Specimen } from "@/components/landing/Specimen";

export default function Home() {
  return (
    <>
      <Hero />
      <Process />
      <Specimen />
      <Doors />
    </>
  );
}
