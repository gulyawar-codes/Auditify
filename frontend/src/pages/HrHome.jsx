import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  ApiError,
  createEmployee,
  deactivateEmployee,
  listDepartments,
  listEmployees,
  listGrades,
  logout,
  updateEmployee,
} from "../api/client";
import { clearSession, loadSession } from "../auth/session";

const EMPTY_FORM = {
  employee_code: "",
  name: "",
  email: "",
  password: "DemoPass123!",
  department_id: "",
  grade_id: "",
  designation: "",
  manager_id: "",
  roles: "EMPLOYEE",
};

function errorMessage(err) {
  if (err instanceof ApiError) {
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

export default function HrHome() {
  const navigate = useNavigate();
  const user = loadSession();
  const [employees, setEmployees] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [grades, setGrades] = useState([]);
  const [form, setForm] = useState(EMPTY_FORM);
  const [editingId, setEditingId] = useState(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [isSaving, setIsSaving] = useState(false);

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

  async function handleLogout() {
    await logout();
    clearSession();
    navigate("/login", { replace: true });
  }

  function startEdit(employee) {
    setEditingId(employee.id);
    setForm({
      employee_code: employee.employee_code,
      name: employee.name,
      email: employee.email,
      password: "",
      department_id: String(employee.department_id),
      grade_id: String(employee.grade_id),
      designation: employee.designation,
      manager_id: employee.manager_id ? String(employee.manager_id) : "",
      roles: (employee.roles || []).join(","),
    });
    setSuccess("");
    setError("");
  }

  function resetForm() {
    setEditingId(null);
    setForm(EMPTY_FORM);
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setIsSaving(true);
    setError("");
    setSuccess("");
    const payload = {
      employee_code: form.employee_code.trim(),
      name: form.name.trim(),
      email: form.email.trim(),
      department_id: Number(form.department_id),
      grade_id: Number(form.grade_id),
      designation: form.designation.trim(),
      manager_id: form.manager_id ? Number(form.manager_id) : null,
      roles: form.roles
        .split(",")
        .map((role) => role.trim().toUpperCase())
        .filter(Boolean),
    };
    try {
      if (editingId) {
        await updateEmployee(editingId, payload);
        setSuccess("Employee updated.");
      } else {
        await createEmployee({ ...payload, password: form.password });
        setSuccess("Employee created.");
      }
      resetForm();
      await loadAll();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setIsSaving(false);
    }
  }

  async function handleDeactivate(employeeId) {
    setError("");
    setSuccess("");
    try {
      await deactivateEmployee(employeeId);
      setSuccess("Employee deactivated.");
      await loadAll();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <main className="page-shell employee-shell">
      <section className="card card-wide">
        <div className="page-header">
          <div>
            <span className="badge">HR</span>
            <h1>{user?.name}</h1>
            <p className="subtitle">Add, edit, and deactivate employees.</p>
          </div>
          <button className="btn btn-secondary btn-inline" type="button" onClick={handleLogout}>
            Log out
          </button>
        </div>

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

        <section className="panel">
          <h2>{editingId ? "Edit employee" : "Create employee"}</h2>
          <form onSubmit={handleSubmit}>
            <div className="field">
              <label htmlFor="employee_code">Employee code</label>
              <input
                id="employee_code"
                value={form.employee_code}
                onChange={(event) => setForm({ ...form, employee_code: event.target.value })}
              />
            </div>
            <div className="field">
              <label htmlFor="name">Name</label>
              <input
                id="name"
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
              />
            </div>
            <div className="field">
              <label htmlFor="email">Email</label>
              <input
                id="email"
                type="email"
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
                  value={form.password}
                  onChange={(event) => setForm({ ...form, password: event.target.value })}
                />
              </div>
            )}
            <div className="field">
              <label htmlFor="department_id">Department</label>
              <select
                id="department_id"
                value={form.department_id}
                onChange={(event) => setForm({ ...form, department_id: event.target.value })}
              >
                <option value="">Select department</option>
                {departments.map((department) => (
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
                value={form.grade_id}
                onChange={(event) => setForm({ ...form, grade_id: event.target.value })}
              >
                <option value="">Select grade</option>
                {grades.map((grade) => (
                  <option key={grade.id} value={grade.id}>
                    {grade.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="designation">Designation</label>
              <input
                id="designation"
                value={form.designation}
                onChange={(event) => setForm({ ...form, designation: event.target.value })}
              />
            </div>
            <div className="field">
              <label htmlFor="manager_id">Reporting manager id</label>
              <input
                id="manager_id"
                value={form.manager_id}
                onChange={(event) => setForm({ ...form, manager_id: event.target.value })}
              />
            </div>
            <div className="field">
              <label htmlFor="roles">Roles (comma separated)</label>
              <input
                id="roles"
                value={form.roles}
                onChange={(event) => setForm({ ...form, roles: event.target.value })}
              />
            </div>
            <button className="btn" type="submit" disabled={isSaving}>
              {editingId ? "Save employee" : "Create employee"}
            </button>
            {editingId && (
              <button className="btn btn-secondary" type="button" onClick={resetForm}>
                Cancel edit
              </button>
            )}
          </form>
        </section>

        <section className="panel">
          <h2>Employees</h2>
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
                  <th>Active</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {employees.map((employee) => (
                  <tr key={employee.id}>
                    <td>{employee.employee_code}</td>
                    <td>{employee.name}</td>
                    <td>{employee.department}</td>
                    <td>{employee.grade}</td>
                    <td>{employee.manager_name || "—"}</td>
                    <td>{(employee.roles || []).join(", ")}</td>
                    <td>{employee.is_active ? "Yes" : "No"}</td>
                    <td>
                      <button
                        className="btn btn-secondary btn-inline"
                        type="button"
                        onClick={() => startEdit(employee)}
                      >
                        Edit
                      </button>
                      {employee.is_active && (
                        <button
                          className="btn btn-secondary btn-inline"
                          type="button"
                          onClick={() => handleDeactivate(employee.id)}
                        >
                          Deactivate
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </section>
    </main>
  );
}
