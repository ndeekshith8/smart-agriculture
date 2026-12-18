const modules = [
  {
    number: "01",
    title: "Crop planning",
    description: "Record soil, water source and farm location before choosing a crop.",
  },
  {
    number: "02",
    title: "Crop support",
    description: "Keep crop activities and field observations together through the season.",
  },
  {
    number: "03",
    title: "Equipment rentals",
    description: "Find nearby agricultural equipment and send a booking request.",
  },
  {
    number: "04",
    title: "Transport",
    description: "Request a suitable vehicle for moving inputs and harvested produce.",
  },
  {
    number: "05",
    title: "Market information",
    description: "Compare available market prices and estimate transport costs.",
  },
  {
    number: "06",
    title: "Expert guidance",
    description: "Connect with agricultural experts when a field issue needs review.",
  },
];

export default function App() {
  return (
    <main className="page-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Smart Agriculture home">
          <span className="brand-mark">SA</span>
          <span>Smart Agriculture</span>
        </a>
        <span className="topbar-note">Built around farmers' needs</span>
      </header>

      <section className="hero">
        <div className="hero-copy">
          <p className="eyebrow">A practical companion for farming</p>
          <h1>Bring your farming work into one place.</h1>
          <p className="hero-description">
            Plan a crop, keep track of field activities, find equipment and
            transport, and make better use of market information.
          </p>
          <div className="hero-actions">
            <a className="primary-link" href="#services">Explore the platform</a>
            <span className="availability">Web application · Development in progress</span>
          </div>
        </div>
        <div className="hero-panel" aria-label="Platform focus">
          <div className="panel-topline">
            <span>FARM WORKSPACE</span>
            <span className="status-dot">● In development</span>
          </div>
          <div className="field-illustration" aria-hidden="true">
            <div className="field-sun" />
            <div className="field-row row-one" />
            <div className="field-row row-two" />
            <div className="field-row row-three" />
            <div className="field-stem stem-one" />
            <div className="field-stem stem-two" />
            <div className="field-stem stem-three" />
          </div>
          <div className="panel-caption">
            <span>One connected workspace</span>
            <strong>From crop planning to selling</strong>
          </div>
        </div>
      </section>

      <section className="services-section" id="services">
        <div className="section-heading">
          <div>
            <p className="eyebrow">What the platform will cover</p>
            <h2>Support across the farming season</h2>
          </div>
          <p>Start with the essentials and add more tools as the project grows.</p>
        </div>
        <div className="service-grid">
          {modules.map((module) => (
            <article className="service-card" key={module.number}>
              <span className="service-number">{module.number}</span>
              <h3>{module.title}</h3>
              <p>{module.description}</p>
            </article>
          ))}
        </div>
      </section>

      <footer className="footer">
        <span>Smart Agriculture</span>
        <span>Designed for practical use in the field.</span>
      </footer>
    </main>
  );
}
