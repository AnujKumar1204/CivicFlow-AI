import "./RoleChoice.css";

export const roles = [
  { id: "student", label: "Student", hint: "Report a campus problem and track its progress." },
  { id: "admin", label: "Administrator", hint: "Use your university administrator account to manage campus complaints." },
  { id: "staff", label: "Staff", hint: "Use your staff account to view and update assigned tasks." },
];

export function RoleChoice({ selected, onChoose, busy }) {
  return (
    <div className="cf-role-choice" role="group" aria-label="Account type">
      {roles.map(({ id, label }) => (
        <button key={id} type="button" aria-pressed={selected === id}
          disabled={busy} onClick={() => onChoose(id)}>
          {label}
        </button>
      ))}
    </div>
  );
}
