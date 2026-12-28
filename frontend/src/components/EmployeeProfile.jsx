function formatRoles(employee) {
  if (Array.isArray(employee?.roles) && employee.roles.length) {
    return employee.roles.join(", ");
  }
  if (typeof employee?.role === "string" && employee.role.trim()) {
    return employee.role;
  }
  return "—";
}

function formatManager(employee) {
  if (!employee?.manager_id && !employee?.manager_name) {
    return "";
  }
  if (employee.manager_name && employee.manager_id) {
    return `${employee.manager_name} (#${employee.manager_id})`;
  }
  return employee.manager_name || `#${employee.manager_id}`;
}

function getInitials(name) {
  if (!name || typeof name !== "string") {
    return "U";
  }
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 1) {
    return parts[0].slice(0, 2).toUpperCase();
  }
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export default function EmployeeProfile({ employee, compact = false }) {
  if (!employee) {
    return null;
  }

  const managerText = formatManager(employee);

  if (compact) {
    return (
      <div className="identity-strip" aria-label="Claim profile">
        <div className="identity-strip-left">
          <span className="identity-strip-avatar">{getInitials(employee.name)}</span>
          <strong>{employee.name || "—"}</strong>
          <span className="identity-strip-meta">
            #{employee.id}
            {employee.email ? ` · ${employee.email}` : ""}
            {employee.department ? ` · ${employee.department}` : ""}
            {managerText ? ` · Reports to: ${managerText}` : ""}
          </span>
        </div>
        <span className="badge" style={{ marginBottom: 0 }}>
          {employee.grade || formatRoles(employee)}
        </span>
      </div>
    );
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
        <dt>Reporting manager</dt>
        <dd>{managerText || "—"}</dd>
      </dl>
    </section>
  );
}
