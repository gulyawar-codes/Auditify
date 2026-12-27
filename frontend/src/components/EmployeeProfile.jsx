function formatRoles(employee) {
  if (Array.isArray(employee?.roles) && employee.roles.length) {
    return employee.roles.join(", ");
  }
  if (typeof employee?.role === "string" && employee.role.trim()) {
    return employee.role;
  }
  return "—";
}

export default function EmployeeProfile({ employee }) {
  if (!employee) {
    return null;
  }

  return (
    <section className="claim-profile">
      <h3>Claim profile</h3>
      <dl className="profile-grid">
        <dt>Employee id</dt>
        <dd>{employee.id}</dd>
        <dt>Name</dt>
        <dd>{employee.name || "—"}</dd>
        <dt>Email</dt>
        <dd>{employee.email || "—"}</dd>
        <dt>Department</dt>
        <dd>{employee.department || "—"}</dd>
        <dt>Grade</dt>
        <dd>{employee.grade || "—"}</dd>
        <dt>Role</dt>
        <dd>{formatRoles(employee)}</dd>
      </dl>
    </section>
  );
}
