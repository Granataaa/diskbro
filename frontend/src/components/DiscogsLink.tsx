/** The credit that Discogs asks for. `href` is the page of the data, when there is one. */
export function DiscogsLink({ href = "https://www.discogs.com" }: { href?: string }) {
  return (
    <a href={href} className="text-indigo-700 hover:underline">
      Data provided by Discogs.
    </a>
  );
}
