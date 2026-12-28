import { useEffect, useMemo, useState } from "react";

import {
  activateEmployee,
  ApiError,
  createEmployee,
  deactivateEmployee,
  listDepartments,
  listEmployees,
  listGrades,
  updateEmployee,
} from "../api/client";
import { loadSession } from "../auth/session";
import AppShell from "../components/AppShell";

const ASSIGNABLE_ROLES = [
  { code: "EMPLOYEE", label: "Employee" },
  { code: "FINANCE", label: "Finance" },
  { code: "HR_ADMIN", label: "HR Admin" },
  { code: "MD", label: "MD" },
];

const EMPTY_FORM = {
  employee_code: "",
  name: "",
  email: "",
  password: "DemoPass123!",
  department_id: "",
  grade_id: "",
  designation: "",
  manager_id: "",
  roles: ["EMPLOYEE"],
};

function errorMessage(err) {
  if (err instanceof ApiError) {
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

export default function HrHome() {
  const user = loadSession();
  const [employees, setEmployees] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [grades, setGrades] = useState([]);
  const [form, setForm] = useState(EMPTY_FORM);
  const [editingId, setEditingId] = useState(null);
  const [editingEmployee, setEditingEmployee] = useState(null);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);
  const [deptFilter, setDeptFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [error, setError] = useState("");
  const [formError, setFormError] = useState("");
  const [success, setSuccess] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [togglingId, setTogglingId] = useState(null);

  const isEditingSelf = editingId !== null && editingId === user?.id;

  async function loadAll() {
    try {
      const [rows, departmentRows, gradeRows] = await Promise.all([
        listEmployees(),
        listDepartments(),
        listGrades(),
      ]);
      setEmployees(Array.isArray(rows) ? rows : []);
      setDepartments(Array.isArray(departmentRows) ? departmentRows : []);
      setGrades(Array.isArray(gradeRows) ? gradeRows : []);
      setError("");
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  useEffect(() => {
    loadAll();
  }, [user?.id]);

  useEffect(() => {
    if (!isDrawerOpen) {
      return undefined;
    }
    function handleKeyDown(event) {
      if (event.key === "Escape" && !isSaving) {
        closeDrawer();
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isDrawerOpen, isSaving]);

  const visibleEmployees = useMemo(
    () =>
      employees.filter(
        (employee) =>
          employee.id !== 1 &&
          String(employee.department || "").toUpperCase() !== "SYSTEM",
      ),
    [employees],
  );

  const employeeById = useMemo(() => {
    const map = new Map();
    for (const employee of employees) {
      map.set(employee.id, employee);
    }
    return map;
  }, [employees]);

  const visibleDepartments = useMemo(
    () =>
      departments.filter(
        (department) => String(department.name || "").toUpperCase() !== "SYSTEM",
      ),
    [departments],
  );

  const deptScopedEmployees = useMemo(() => {
    if (deptFilter === "ALL") {
      return visibleEmployees;
    }
    return visibleEmployees.filter((employee) => employee.department === deptFilter);
  }, [visibleEmployees, deptFilter]);

  const filteredEmployees = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    return deptScopedEmployees.filter((employee) => {
      if (statusFilter === "ACTIVE" && !employee.is_active) {
        return false;
      }
      if (statusFilter === "INACTIVE" && employee.is_active) {
        return false;
      }
      if (!query) {
        return true;
      }
      return (
        String(employee.name || "").toLowerCase().includes(query) ||
        String(employee.email || "").toLowerCase().includes(query) ||
        String(employee.employee_code || "").toLowerCase().includes(query)
      );
    });
  }, [deptScopedEmployees, statusFilter, searchQuery]);

  const activeCount = useMemo(
    () => deptScopedEmployees.filter((employee) => employee.is_active).length,
    [deptScopedEmployees],
  );
  const inactiveCount = deptScopedEmployees.length - activeCount;

  const managerOptions = useMemo(() => {
    const options = visibleEmployees.filter(
      (employee) => employee.is_active && employee.id !== editingId,
    );
    if (editingEmployee?.manager_id) {
      const currentManager = employeeById.get(editingEmployee.manager_id);
      if (currentManager && !currentManager.is_active) {
        return [currentManager, ...options];
      }
    }
    return options;
  }, [visibleEmployees, editingId, editingEmployee, employeeById]);

  const financeWillBeRequested =
    form.roles.includes("FINANCE") &&
    !(editingEmployee?.roles || []).includes("FINANCE");

  function openCreateDrawer() {
    setEditingId(null);
    setEditingEmployee(null);
    setForm(EMPTY_FORM);
    setFormError("");
    setSuccess("");
    setIsDrawerOpen(true);
  }

  function openEditDrawer(employee) {
    setEditingId(employee.id);
    setEditingEmployee(employee);
    setForm({
      employee_code: employee.employee_code,
      name: employee.name,
      email: employee.email,
      password: "",
      department_id: String(employee.department_id),
      grade_id: String(employee.grade_id),
      designation: employee.designation,
      manager_id: employee.manager_id ? String(employee.manager_id) : "",
      roles: Array.isArray(employee.roles) && employee.roles.length
        ? [...employee.roles]
        : ["EMPLOYEE"],
    });
    setFormError("");
    setSuccess("");
    setIsDrawerOpen(true);
  }

  function closeDrawer() {
    setIsDrawerOpen(false);
    setEditingId(null);
    setEditingEmployee(null);
    setForm(EMPTY_FORM);
    setFormError("");
  }

  function toggleRole(roleCode) {
    if (isEditingSelf) {
      return;
    }
    setForm((current) => {
      const exists = current.roles.includes(roleCode);
      const nextRoles = exists
        ? current.roles.filter((code) => code !== roleCode)
        : [...current.roles, roleCode];
      return { ...current, roles: nextRoles };
    });
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (!form.roles.length) {
      setFormError("Select at least one role.");
      return;
    }
    setIsSaving(true);
    setFormError("");
    setSuccess("");
    const payload = {
      employee_code: form.employee_code.trim(),
      name: form.name.trim(),
      email: form.email.trim(),
      department_id: Number(form.department_id),
      grade_id: Number(form.grade_id),
      designation: form.designation.trim(),
      manager_id: form.manager_id ? Number(form.manager_id) : null,
      roles: form.roles,
    };
    try {
      if (editingId) {
        const result = await updateEmployee(editingId, payload);
        setSuccess(
          result.status === 202
            ? "Employee updated. Finance role request sent to MD for approval."
            : "Employee updated.",
        );
      } else {
        const result = await createEmployee({ ...payload, password: form.password });
        setSuccess(
          result.status === 202
            ? "Employee created. Finance role request sent to MD for approval."
            : "Employee created.",
        );
      }
      closeDrawer();
      await loadAll();
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setIsSaving(false);
    }
  }

  async function handleDeactivate(employee) {
    const confirmed = window.confirm(
      `Deactivate ${employee.name} (${employee.employee_code})? They will no longer be able to log in.`,
    );
    if (!confirmed) {
      return;
    }
    setError("");
    setSuccess("");
    setTogglingId(employee.id);
    try {
      await deactivateEmployee(employee.id);
      setSuccess(`${employee.name} deactivated.`);
      await loadAll();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setTogglingId(null);
    }
  }

  async function handleActivate(employee) {
    setError("");
    setSuccess("");
    setTogglingId(employee.id);
    try {
      await activateEmployee(employee.id);
      const manager = employee.manager_id ? employeeById.get(employee.manager_id) : null;
      const managerInactive = Boolean(manager && !manager.is_active);
      setSuccess(
        managerInactive
          ? `${employee.name} reactivated. Note: their manager (${manager.name}) is inactive—please reassign their manager.`
          : `${employee.name} reactivated.`,
      );
      await loadAll();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setTogglingId(null);
    }
  }

  return (
    <AppShell>
      <div className="ws-header">
        <div>
          <h1>Employee Directory</h1>
          <p className="ws-subtitle">
            Browse, filter, add, edit, and activate or deactivate employees.
          </p>
        </div>
        <button className="btn btn-inline" type="button" onClick={openCreateDrawer}>
          + Create Employee
        </button>
      </div>

      <section className="ws-card">
        {error && (
          <div className="error-banner" role="alert">
            {error}
          </div>
        )}
        {success && (
          <div className="warning-banner" role="status">
            {success}
          </div>
        )}

        <div className="hr-toolbar">
          <div className="notif-chips" role="group" aria-label="Filter employees by department">
            <button
              type="button"
              className={`notif-chip ${deptFilter === "ALL" ? "active" : ""}`}
              aria-pressed={deptFilter === "ALL"}
              onClick={() => setDeptFilter("ALL")}
            >
              <span>All</span>
              <span className="notif-chip-count">{visibleEmployees.length}</span>
            </button>
            {visibleDepartments.map((department) => {
              const count = visibleEmployees.filter(
                (employee) => employee.department === department.name,
              ).length;
              const isActive = deptFilter === department.name;
              return (
                <button
                  key={department.id}
                  type="button"
                  className={`notif-chip ${isActive ? "active" : ""}`}
                  aria-pressed={isActive}
                  onClick={() => setDeptFilter(department.name)}
                >
                  <span>{department.name}</span>
                  <span className="notif-chip-count">{count}</span>
                </button>
              );
            })}
          </div>

          <input
            className="hr-search-input"
            type="search"
            placeholder="Search name, email, or code…"
            aria-label="Search employees"
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
          />
        </div>

        <div className="hr-filter-row">
          <div className="notif-chips" role="group" aria-label="Filter employees by status">
            <button
              type="button"
              className={`notif-chip ${statusFilter === "ALL" ? "active" : ""}`}
              aria-pressed={statusFilter === "ALL"}
              onClick={() => setStatusFilter("ALL")}
            >
              <span>All statuses</span>
              <span className="notif-chip-count">{deptScopedEmployees.length}</span>
            </button>
            <button
              type="button"
              className={`notif-chip ${statusFilter === "ACTIVE" ? "active" : ""}`}
              aria-pressed={statusFilter === "ACTIVE"}
              onClick={() => setStatusFilter("ACTIVE")}
            >
              <span>Active</span>
              <span className="notif-chip-count">{activeCount}</span>
            </button>
            <button
              type="button"
              className={`notif-chip ${statusFilter === "INACTIVE" ? "active" : ""}`}
              aria-pressed={statusFilter === "INACTIVE"}
              onClick={() => setStatusFilter("INACTIVE")}
            >
              <span>Inactive</span>
              <span className="notif-chip-count">{inactiveCount}</span>
            </button>
          </div>
        </div>

        <section className="panel">
          <h2>Employees</h2>
          {!filteredEmployees.length ? (
            <p className="empty-state">No employees match the selected filters.</p>
          ) : (
            <div className="table-wrap">
              <table className="claim-table">
                <thead>
                  <tr>
                    <th>Code</th>
                    <th>Name</th>
                    <th>Department</th>
                    <th>Grade</th>
                    <th>Manager</th>
                    <th>Roles</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredEmployees.map((employee) => {
                    const manager = employee.manager_id
                      ? employeeById.get(employee.manager_id)
                      : null;
                    const managerInactive = Boolean(manager && !manager.is_active);
                    const isSelf = employee.id === user?.id;
                    const isBusy = togglingId === employee.id;
                    return (
                      <tr key={employee.id}>
                        <td className="mono-label">{employee.employee_code}</td>
                        <td>{employee.name}</td>
                        <td>{employee.department}</td>
                        <td>{employee.grade}</td>
                        <td>
                          {employee.manager_name || "—"}
                          {managerInactive && (
                            <span className="hr-manager-warn">Inactive mgr</span>
                          )}
                        </td>
                        <td>{(employee.roles || []).join(", ")}</td>
                        <td>
                          <span
                            className={`status-pill ${
                              employee.is_active
                                ? "status-pill-auto_approved"
                                : "status-pill-rejected"
                            }`}
                          >
                            {employee.is_active ? "Active" : "Inactive"}
                          </span>
                        </td>
                        <td className="hr-actions-cell">
                          <button
                            className="btn btn-secondary btn-inline"
                            type="button"
                            onClick={() => openEditDrawer(employee)}
                          >
                            Edit
                          </button>
                          {employee.is_active ? (
                            !isSelf && (
                              <button
                                className="btn btn-secondary btn-inline"
                                type="button"
                                disabled={isBusy}
                                onClick={() => handleDeactivate(employee)}
                              >
                                {isBusy ? "Saving…" : "Deactivate"}
                              </button>
                            )
                          ) : (
                            <button
                              className="btn btn-secondary btn-inline"
                              type="button"
                              disabled={isBusy}
                              onClick={() => handleActivate(employee)}
                            >
                              {isBusy ? "Saving…" : "Activate"}
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </section>

      {isDrawerOpen && (
        <div
          className="hr-drawer-backdrop"
          role="presentation"
          onClick={(event) => {
            if (event.target === event.currentTarget && !isSaving) {
              closeDrawer();
            }
          }}
        >
          <aside
            className="hr-drawer"
            role="dialog"
            aria-modal="true"
            aria-labelledby="hr-drawer-title"
          >
            <div className="hr-drawer-header">
              <div>
                <h2 id="hr-drawer-title">
                  {editingId ? "Edit employee" : "Create employee"}
                </h2>
                <p className="hr-drawer-subtitle">
                  {editingId
                    ? `Update profile details for ${editingEmployee?.name || "employee"}.`
                    : "Add a new employee to the directory."}
                </p>
              </div>
              <button
                className="hr-drawer-close"
                type="button"
                aria-label="Close employee panel"
                disabled={isSaving}
                onClick={closeDrawer}
              >
                &times;
              </button>
            </div>

            <form className="hr-drawer-form" onSubmit={handleSubmit}>
              <div className="hr-drawer-body">
                {formError && (
                  <div className="error-banner" role="alert">
                    {formError}
                  </div>
                )}

                <div className="field">
                  <label htmlFor="employee_code">Employee code</label>
                  <input
                    id="employee_code"
                    required
                    value={form.employee_code}
                    onChange={(event) =>
                      setForm({ ...form, employee_code: event.target.value })
                    }
                  />
                </div>

                <div className="field">
                  <label htmlFor="name">Name</label>
                  <input
                    id="name"
                    required
                    value={form.name}
                    onChange={(event) => setForm({ ...form, name: event.target.value })}
                  />
                </div>

                <div className="field">
                  <label htmlFor="email">Email</label>
                  <input
                    id="email"
                    type="email"
                    required
                    value={form.email}
                    onChange={(event) => setForm({ ...form, email: event.target.value })}
                  />
                </div>

                {!editingId && (
                  <div className="field">
                    <label htmlFor="password">Password</label>
                    <input
                      id="password"
                      type="password"
                      required
                      value={form.password}
                      onChange={(event) =>
                        setForm({ ...form, password: event.target.value })
                      }
                    />
                  </div>
                )}

                <div className="field">
                  <label htmlFor="department_id">Department</label>
                  <select
                    id="department_id"
                    required
                    value={form.department_id}
                    onChange={(event) =>
                      setForm({ ...form, department_id: event.target.value })
                    }
                  >
                    <option value="">Select department</option>
                    {visibleDepartments.map((department) => (
                      <option key={department.id} value={department.id}>
                        {department.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="grade_id">Grade</label>
                  <select
                    id="grade_id"
                    required
                    disabled={isEditingSelf}
                    value={form.grade_id}
                    onChange={(event) =>
                      setForm({ ...form, grade_id: event.target.value })
                    }
                  >
                    <option value="">Select grade</option>
                    {grades.map((grade) => (
                      <option key={grade.id} value={grade.id}>
                        {grade.name}
                      </option>
                    ))}
                  </select>
                  {isEditingSelf && (
                    <p className="hr-field-hint">
                      HR cannot change their own grade.
                    </p>
                  )}
                </div>

                <div className="field">
                  <label htmlFor="designation">Designation</label>
                  <input
                    id="designation"
                    required
                    value={form.designation}
                    onChange={(event) =>
                      setForm({ ...form, designation: event.target.value })
                    }
                  />
                </div>

                <div className="field">
                  <label htmlFor="manager_id">Reporting manager</label>
                  <select
                    id="manager_id"
                    value={form.manager_id}
                    onChange={(event) =>
                      setForm({ ...form, manager_id: event.target.value })
                    }
                  >
                    <option value="">No reporting manager</option>
                    {managerOptions.map((option) => (
                      <option key={option.id} value={option.id}>
                        {option.name} ({option.employee_code} · {option.department}
                        {option.is_active ? "" : " · Inactive"})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="field">
                  <label>Roles</label>
                  <div className="hr-role-group" role="group" aria-label="Employee roles">
                    {ASSIGNABLE_ROLES.map((role) => {
                      const checked = form.roles.includes(role.code);
                      return (
                        <label
                          key={role.code}
                          className={`hr-role-option ${isEditingSelf ? "disabled" : ""}`}
                        >
                          <input
                            type="checkbox"
                            checked={checked}
                            disabled={isEditingSelf}
                            onChange={() => toggleRole(role.code)}
                          />
                          <span>{role.label}</span>
                        </label>
                      );
                    })}
                  </div>
                  {isEditingSelf ? (
                    <p className="hr-field-hint">
                      HR cannot change their own roles.
                    </p>
                  ) : financeWillBeRequested ? (
                    <p className="hr-field-hint">
                      Adding Finance sends an approval request to the MD.
                    </p>
                  ) : null}
                </div>
              </div>

              <div className="hr-drawer-footer">
                <button className="btn" type="submit" disabled={isSaving}>
                  {isSaving
                    ? "Saving…"
                    : editingId
                      ? "Save changes"
                      : "Create employee"}
                </button>
                <button
                  className="btn btn-secondary"
                  type="button"
                  disabled={isSaving}
                  onClick={closeDrawer}
                >
                  Cancel
                </button>
              </div>
            </form>
          </aside>
        </div>
      )}
    </AppShell>
  );
}
