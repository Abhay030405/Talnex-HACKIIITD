import { ButtonLink } from "@/components/ui/Button";

const DOORS = [
  {
    title: "For hackathon organizers",
    text: "Paste each team's live link. Click a project to test it: TalNex uses the site like a real person and shows every step, with screenshots, in a chat you can ask questions in.",
    href: "/hackathon",
    go: "I run a hackathon",
  },
  {
    title: "For recruiters",
    text: "Upload a resume and TalNex puts each project and its links in its own box. Click one to test what the resume says it does, and see what really works.",
    href: "/recruiter",
    go: "I am a recruiter",
  },
];

export function Doors() {
  return (
    <section className="doors-split wrap" aria-label="Who TalNex is for">
      {DOORS.map((door) => (
        <div key={door.href} className="doors-split__col">
          <h2 className="doors-split__title">{door.title}</h2>
          <p className="doors-split__text">{door.text}</p>
          <ButtonLink href={door.href} variant="secondary">
            {door.go}
          </ButtonLink>
        </div>
      ))}
    </section>
  );
}
