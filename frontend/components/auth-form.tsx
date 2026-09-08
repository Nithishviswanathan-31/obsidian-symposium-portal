"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { useAuth } from "@/components/auth-provider";

function homeForRole(role: "PARTICIPANT" | "JUDGE" | "ADMIN"): string {
  if (role === "ADMIN") return "/admin";
  if (role === "JUDGE") return "/judge";
  return "/participant";
}

export function LoginForm() {
  const { signIn, loading, error } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitted, setSubmitted] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitted(true);
    try {
      const signedIn = await signIn(email, password);
      router.replace(homeForRole(signedIn.role));
    } catch {
      setSubmitted(false);
    }
  }

  return (
    <form className="auth-form" onSubmit={submit}>
      <label>Email<input name="email" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
      <label>Password<input name="password" type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} required /></label>
      {error ? <p className="form-error" role="alert">{error}</p> : null}
      <button type="submit" disabled={loading || submitted}>{submitted ? "Signing in…" : "Sign in"}</button>
      <p className="form-note">New here? <Link href="/register">Create a participant account</Link></p>
    </form>
  );
}

export function RegisterForm() {
  const { signUp, loading, error } = useAuth();
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [contactPhone, setContactPhone] = useState("");
  const [whatsappNumber, setWhatsappNumber] = useState("");
  const [college, setCollege] = useState("");
  const [department, setDepartment] = useState("");
  const [course, setCourse] = useState("");
  const [studentId, setStudentId] = useState("");
  const [yearOfStudy, setYearOfStudy] = useState("");
  const [semester, setSemester] = useState("");
  const [submitted, setSubmitted] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitted(true);
    if (password !== confirmPassword) {
      setSubmitted(false);
      return;
    }
    try {
      const signedUp = await signUp({
        email, full_name: fullName, password, contact_phone: contactPhone,
        whatsapp_number: whatsappNumber || null, college, department, course,
        student_id: studentId, year_of_study: Number(yearOfStudy), semester: Number(semester),
      });
      router.replace(homeForRole(signedUp.role));
    } catch {
      setSubmitted(false);
    }
  }

  return (
    <form className="auth-form" onSubmit={submit}>
      <label>Full name<input name="full_name" type="text" autoComplete="name" value={fullName} onChange={(event) => setFullName(event.target.value)} required /></label>
      <label>Email<input name="email" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
      <label>Password<input name="password" type="password" autoComplete="new-password" minLength={12} value={password} onChange={(event) => setPassword(event.target.value)} required /></label>
      <label>Confirm password<input name="confirm_password" type="password" autoComplete="new-password" minLength={12} value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} required /></label>
      <p className="eyebrow">Personal details</p>
      <label>Mobile / contact number<input name="contact_phone" type="tel" autoComplete="tel" value={contactPhone} onChange={(event) => setContactPhone(event.target.value)} required /></label>
      <label>WhatsApp number (optional)<input name="whatsapp_number" type="tel" autoComplete="tel" value={whatsappNumber} onChange={(event) => setWhatsappNumber(event.target.value)} /></label>
      <p className="eyebrow">Academic details</p>
      <label>College<input name="college" value={college} onChange={(event) => setCollege(event.target.value)} required /></label>
      <label>Department<input name="department" value={department} onChange={(event) => setDepartment(event.target.value)} required /></label>
      <label>Course / program<input name="course" value={course} onChange={(event) => setCourse(event.target.value)} required /></label>
      <label>Student ID / register number<input name="student_id" value={studentId} onChange={(event) => setStudentId(event.target.value)} required /></label>
      <label>Year of study<input name="year_of_study" type="number" min="1" max="10" value={yearOfStudy} onChange={(event) => setYearOfStudy(event.target.value)} required /></label>
      <label>Semester<input name="semester" type="number" min="1" max="12" value={semester} onChange={(event) => setSemester(event.target.value)} required /></label>
      {password && confirmPassword && password !== confirmPassword ? <p className="form-error" role="alert">Passwords must match.</p> : null}
      {error ? <p className="form-error" role="alert">{error}</p> : null}
      <button type="submit" disabled={loading || submitted}>{submitted ? "Creating account…" : "Create account"}</button>
      <p className="form-note">Already registered? <Link href="/login">Sign in</Link></p>
    </form>
  );
}
