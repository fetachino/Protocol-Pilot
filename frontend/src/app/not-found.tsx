import Link from "next/link";

export default function NotFound() {
  return (
    <div className="notfound">
      <p className="eyebrow">Off the flight path</p>
      <h1>This page is not on the route.</h1>
      <p className="lede">
        The link may be old, or the protocol ID is outside the pre-built demo range (1 to 60). Head back to
        the flight deck to open the demo protocols.
      </p>
      <Link className="btn btn-primary" href="/">
        Back to the flight deck <span className="arrow">→</span>
      </Link>
    </div>
  );
}
