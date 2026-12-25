import { DOCUMENT_GROUPS } from "@/lib/documents";

export function DocumentTable() {
  return DOCUMENT_GROUPS.map((group) => (
    <section key={group.title}>
      <h2>{group.title}</h2>
      <div className="overflow-x-auto">
        <table>
          <thead>
            <tr>
              <th>Document</th>
              <th>Fields</th>
              <th>Check</th>
            </tr>
          </thead>
          <tbody>
            {group.documents.map((document) => (
              <tr key={document.name}>
                <td>
                  {document.name}
                  <br />
                  <code>{document.id}</code>
                  {document.experimental ? (
                    <>
                      <br />
                      Experimental
                    </>
                  ) : null}
                </td>
                <td>{document.fields}</td>
                <td>{document.check}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  ));
}
