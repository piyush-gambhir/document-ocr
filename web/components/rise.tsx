/** A headline whose words rise into place one after another. */
export function Rise({ children }: { children: string }) {
  return children.split(" ").map((word, index) => (
    <span key={index}>
      {index > 0 ? " " : null}
      <span className="rise">
        <span style={{ animationDelay: `${index * 55}ms` }}>{word}</span>
      </span>
    </span>
  ));
}
