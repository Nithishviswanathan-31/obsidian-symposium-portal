const coordinators = [
  {
    name: "Nithish Viswanathan",
    phone: "7904243181",
    email: "nithishviswanathan31@gmail.com",
    role: "Secretary",
  },
  {
    name: "Rishikesh Ragav ET",
    phone: "9994320609",
    email: "rishikeshragav2007@proton.me",
    role: "President",
  },
  {
    name: "Kishan Kumar S V",
    phone: "8148487408",
    email: "svkishankumar@gmail.com",
    role: "Vice-President",
  },
];

export function CoordinatorSection() {
  return (
    <section className="coordinator-section" aria-labelledby="coordinator-title">
      <div className="coordinator-intro">
        <p className="eyebrow">The people behind the room</p>
        <h2 id="coordinator-title">Good events are made by people who care about the details.</h2>
        <p>Questions about an event or registration? Reach the OBSIDIAN coordinators directly.</p>
      </div>
      <div className="coordinator-list" aria-label="OBSIDIAN coordinators">
        {coordinators.map((coordinator) => (
          <article className="coordinator-card" key={coordinator.email}>
            <p className="coordinator-role">{coordinator.role}</p>
            <h3>{coordinator.name}</h3>
            <address className="coordinator-contact">
              <a href={`tel:${coordinator.phone}`} aria-label={`Call ${coordinator.name}`}>
                {coordinator.phone}
              </a>
              <a href={`mailto:${coordinator.email}`} aria-label={`Email ${coordinator.name}`}>
                {coordinator.email}
              </a>
            </address>
          </article>
        ))}
      </div>
    </section>
  );
}
