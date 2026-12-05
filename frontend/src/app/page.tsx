import Link from "next/link";

import RouteChart from "@/components/RouteChart";

export default function HomePage() {
  return (
    <div className="shell">
      <header className="topbar">
        <Link href="/" className="wordmark">
          <span className="wordmark-mark" aria-hidden="true" />
          JobPilot
        </Link>
        <Link href="/login" className="btn btn-quiet">
          Sign in
        </Link>
      </header>

      <main>
        <section className="hero">
          <h1 className="display hero-title">Plot your job search.</h1>
          <p className="lede">
            Keep every role you find in one place, check each one against what you actually
            want, and always know your next move.
          </p>
          <div className="actions">
            <Link href="/login?mode=signup" className="btn">
              Create your account
            </Link>
            <Link href="/login" className="btn btn-quiet">
              Sign in
            </Link>
          </div>
        </section>

        <RouteChart />

        <section className="promises">
          <div className="panel">
            <h2 className="display">What JobPilot does</h2>
            <ul>
              <li>Keeps every job you are considering in one place, with its source and full description.</li>
              <li>Checks each role against your hard requirements first: location, salary floor and exclusions.</li>
              <li>Tracks every application, the resume version you sent, and when to follow up.</li>
              <li>Keeps your search private to your account.</li>
            </ul>
          </div>
          <div className="panel panel-never">
            <h2 className="display">What it will never do</h2>
            <ul>
              <li>Submit an application or send a message without you.</li>
              <li>Invent a qualification, contact, listing or result.</li>
              <li>Promise interviews or offers.</li>
              <li>Show your data to another user.</li>
            </ul>
          </div>
        </section>
      </main>

      <footer className="site-footer">JobPilot is in private development.</footer>
    </div>
  );
}