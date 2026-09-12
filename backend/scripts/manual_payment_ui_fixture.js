// Browser-only fixtures. Loaded explicitly by the local browser test CLI;
// never imported by the application and never connects to a payment provider.
(() => {
  const timestamp = "2026-09-11T10:00:00Z";
  const settings = { upi_id: "7904243181-2@ybl", payee_name: "Nithish Viswanathan", payment_mobile: "7904243181", instructions: "Provide a UTR or screenshot after payment.", qr_image: "/payment/phonepe-qr.png", manual_payment_enabled: true };
  const events = ["Byte & Knight", "AdZap"].map((name, index) => ({ id: `event-${index}`, code: `EVENT-${index}`, name, capability: "INDIVIDUAL", fee_paise: 15000 }));
  const initial = { id: "fixture-registration", registration_number: "OBS-TEST-0001", participant_name: "Vijay Kumar", college: "Fixture College", status: "PENDING_PAYMENT", payments_enabled: false, payment: { id: "fixture-obligation", status: "PENDING", amount_paise: 30000, amount_paid_paise: 0 }, participations: events.map((event) => ({ id: event.id, event_name: event.name, event_code: event.code, participation_type: "INDIVIDUAL", team_name: null, roster_names: ["Vijay Kumar"], roster_count: 1 })) };
  const store = () => JSON.parse(sessionStorage.getItem("manual-ui-fixture") || JSON.stringify({ registration: initial, payment: null }));
  const save = (value) => sessionStorage.setItem("manual-ui-fixture", JSON.stringify(value));
  const original = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const url = new URL(typeof input === "string" ? input : input.url, location.origin);
    if (!url.pathname.startsWith("/api/")) return original(input, init);
    const state = store();
    const body = init?.body ? JSON.parse(init.body) : {};
    let result;
    const path = url.pathname;
    if (/payment-order|payment\/verify/.test(path)) throw new Error("Gateway called in manual UI test");
    if (path.endsWith("/auth/me")) result = { user: { id: "fixture-user", full_name: "Vijay Kumar", role: sessionStorage.getItem("fixture-role") || "PARTICIPANT", email: "vijay@example.test", is_active: true } };
    else if (path.endsWith("/events")) result = events;
    else if (path.endsWith("/teams")) result = [];
    else if (path.endsWith("/registrations/quote")) result = { amount_paise: body.selected_events.length * 15000 };
    else if (path.endsWith("/me/registrations")) {
      if (init?.method === "POST") { state.registration.participations = initial.participations.filter((part) => body.selected_events.some((event) => event.event_code === part.event_code)); state.registration.payment.amount_paise = body.selected_events.length * 15000; save(state); result = state.registration; }
      else result = [state.registration];
    } else if (path.endsWith("/manual-payment")) {
      if (init?.method === "POST") { state.payment = { id: "fixture-payment", provider: "MANUAL_UPI", status: "PENDING_VERIFICATION", amount_paise: state.registration.payment.amount_paise, utr: body.utr, has_screenshot: Boolean(body.screenshot), submitted_at: timestamp, receipt: null }; state.registration.payment.status = "PENDING_VERIFICATION"; save(state); }
      result = { settings, payment: state.payment };
    } else if (path.endsWith("/review")) {
      state.payment.status = body.action === "APPROVE" ? "PAID" : "REJECTED";
      state.payment.rejection_reason = body.reason;
      state.registration.payment.status = state.payment.status;
      if (body.action === "APPROVE") { state.registration.status = "CONFIRMED"; state.registration.payment.amount_paid_paise = state.registration.payment.amount_paise; state.payment.receipt = { receipt_number: "RCPT-OBS-TEST-0001", participant_name: "Vijay Kumar", college: "Fixture College", registration_number: "OBS-TEST-0001", events: state.registration.participations, payment_method: "Manual UPI", amount_paise: state.payment.amount_paise, utr: state.payment.utr, payment_date: timestamp }; }
      save(state); result = state.payment;
    } else if (path.endsWith("/admin/manual-payments")) result = state.payment ? [{ ...state.payment, participant_name: "Vijay Kumar", college: "Fixture College", department: "Computing", course: "MCA", student_id: "REG-123", contact_phone: "7904243181", email: "vijay@example.test", registration_number: "OBS-TEST-0001", registration_status: state.registration.status, amount_due_paise: state.registration.payment.amount_paise - state.registration.payment.amount_paid_paise, events: state.registration.participations.map((part) => ({ ...part, roster_names: "Vijay Kumar", selected_member_count: 1 })) }] : [];
    else if (path.endsWith("/payment-settings")) result = settings;
    else if (path.includes("/me/registrations/")) result = state.registration;
    else result = [];
    return new Response(JSON.stringify(result), { status: 200, headers: { "Content-Type": "application/json" } });
  };
})();
