const API_BASE = "http://127.0.0.1:8000/api/v1";

const form = document.querySelector("#recommendation-form");
const submitButton = document.querySelector("#submit-button");
const statusMessage = document.querySelector("#status-message");
const resultsSection = document.querySelector("#results-section");
const resultSummary = document.querySelector("#result-summary");
const candidateList = document.querySelector("#candidate-list");
const selects = {
  investment_period_id: document.querySelector("#investment-period-id"),
  theme_id: document.querySelector("#theme-id"),
  risk_profile_id: document.querySelector("#risk-profile-id"),
};
let optionsVersion = null;

const numberFormatter = new Intl.NumberFormat("ko-KR", { maximumFractionDigits: 2 });

function showStatus(state, message) {
  statusMessage.dataset.state = state;
  statusMessage.textContent = message;
  statusMessage.hidden = false;
}

function validationMessage(body) {
  const detail = body?.detail;
  if (detail && typeof detail === "object" && !Array.isArray(detail)) {
    return detail.message || "요청을 처리하지 못했습니다.";
  }
  if (!Array.isArray(detail)) {
    return "입력값 또는 서버 상태를 확인해 주세요.";
  }

  const details = detail
    .map((item) => {
      const field = Array.isArray(item.loc) ? item.loc.at(-1) : null;
      return field ? `${field}: ${item.msg}` : item.msg;
    })
    .filter(Boolean);

  return details.length ? details.join(" · ") : "입력값을 확인해 주세요.";
}

function addOptions(select, options) {
  for (const option of options) {
    const element = document.createElement("option");
    element.value = option.id;
    element.textContent = option.label;
    select.append(element);
  }
}

async function loadOptions() {
  try {
    const response = await fetch(`${API_BASE}/options`);
    const catalog = await response.json();
    if (!response.ok) throw new Error("입력 선택지를 불러오지 못했습니다.");
    addOptions(selects.investment_period_id, catalog.periods || []);
    addOptions(selects.theme_id, catalog.themes || []);
    addOptions(selects.risk_profile_id, catalog.risk_profiles || []);
    optionsVersion = catalog.options_version;
    submitButton.disabled = false;
  } catch {
    showStatus("error", "Backend에서 선택지를 불러오지 못했습니다. Backend 서버를 먼저 실행해 주세요.");
    submitButton.disabled = true;
  }
}

function addText(parent, tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.textContent = text;
  parent.append(element);
  return element;
}

function formatMetric(metric) {
  const value = numberFormatter.format(metric.value);
  return metric.unit === "원" ? `${value}원` : `${value}${metric.unit}`;
}

function renderCandidate(candidate) {
  const card = document.createElement("article");
  card.className = "candidate-card";
  const heading = document.createElement("div");
  heading.className = "candidate-heading";
  addText(heading, "span", "rank-badge", `#${candidate.rank}`);
  const title = document.createElement("div");
  addText(title, "h3", "candidate-name", candidate.official_name);
  addText(title, "p", "candidate-meta", `${candidate.etf_code}${candidate.index_name ? ` · ${candidate.index_name}` : ""}`);
  heading.append(title);
  addText(heading, "span", "score-badge", `${numberFormatter.format(candidate.score)}점`);
  card.append(heading);

  const metrics = document.createElement("dl");
  metrics.className = "metric-grid";
  for (const metric of candidate.metrics || []) {
    const item = document.createElement("div");
    item.className = "metric-item";
    addText(item, "dt", "", metric.label);
    addText(item, "dd", "", formatMetric(metric));
    metrics.append(item);
  }
  card.append(metrics);

  const evidence = document.createElement("div");
  evidence.className = "evidence-block";
  addText(evidence, "h4", "", "테마 매칭 근거");
  for (const item of candidate.theme_evidence || []) {
    addText(evidence, "p", "evidence-line", `${item.field}: “${item.matched_text}” · 일치 키워드 ${item.matched_keyword}`);
  }
  card.append(evidence);

  const filters = document.createElement("ul");
  filters.className = "filter-list";
  for (const item of candidate.filter_results || []) {
    const row = document.createElement("li");
    row.dataset.passed = String(item.passed);
    addText(row, "span", "filter-label", item.label);
    addText(row, "span", "filter-reason", item.reason);
    filters.append(row);
  }
  card.append(filters);
  return card;
}

function renderResult(result) {
  resultsSection.hidden = false;
  resultSummary.replaceChildren();
  candidateList.replaceChildren();
  const resultStateLabels = {
    COMPLETED: "비교 완료",
    DATA_INSUFFICIENT: "자료 부족",
    NO_THEME_MATCH: "테마 매칭 후보 없음",
    NO_ELIGIBLE_CANDIDATES: "조건 충족 후보 없음",
  };
  addText(resultSummary, "p", "result-state", resultStateLabels[result.status] || "비교 불가");
  addText(resultSummary, "h2", "", result.message);
  addText(
    resultSummary,
    "p",
    "result-meta",
    `후보 ${result.candidate_count}개 · KRX 기준일 ${result.as_of_date || "확인 불가"} · 수집 ${new Date(result.collected_at).toLocaleString("ko-KR")}`,
  );
  addText(resultSummary, "p", "result-id", `결과 ID ${result.result_id} · 규칙 ${result.rule_version}`);
  if (result.request_summary) {
    const labels = Object.values(selects).map((select) => select.selectedOptions[0]?.textContent || "");
    addText(resultSummary, "p", "result-meta", `요청 조건 · ${numberFormatter.format(result.request_summary.investment_amount)}원 · ${labels.join(" · ")}`);
  }
  for (const reason of result.excluded_reasons || []) addText(resultSummary, "p", "excluded-note", reason);
  const missingCloseCount = result.data_quality?.missing_close_observation_count || 0;
  const affectedEtfCount = result.data_quality?.affected_etf_count || 0;
  if (missingCloseCount > 0) {
    addText(
      resultSummary,
      "p",
      "excluded-note",
      `종가 누락 관측 ${missingCloseCount}건(${affectedEtfCount}개 ETF): 해당 날짜만 계산에서 제외했으며 가격을 보간하지 않았습니다.`,
    );
  }
  for (const candidate of result.candidates || []) candidateList.append(renderCandidate(candidate));
}

loadOptions();

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  statusMessage.hidden = true;
  resultsSection.hidden = true;

  if (!form.reportValidity()) {
    return;
  }

  const formData = new FormData(form);
  const investmentAmount = Number(formData.get("investment_amount"));
  if (!Number.isSafeInteger(investmentAmount) || investmentAmount <= 0) {
    showStatus("error", "투자금은 0보다 큰 정수로 입력해 주세요.");
    return;
  }

  const payload = {
    investment_amount: investmentAmount,
    options_version: optionsVersion,
    investment_period_id: String(formData.get("investment_period_id")).trim(),
    theme_id: String(formData.get("theme_id")).trim(),
    risk_profile_id: String(formData.get("risk_profile_id")).trim(),
  };

  submitButton.disabled = true;
  showStatus("pending", "KRX 자료를 확인하고 후보 지표를 계산하고 있습니다. 자료 수집에 시간이 걸릴 수 있습니다.");

  try {
    const response = await fetch(`${API_BASE}/recommendations`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const body = await response.json().catch(() => ({}));

    if (response.status === 422) {
      showStatus("error", validationMessage(body));
      return;
    }

    if (!response.ok) {
      showStatus("error", validationMessage(body));
      return;
    }

    renderResult(body);
    showStatus(body.status === "COMPLETED" ? "success" : "error", body.message);
  } catch {
    showStatus("error", "Backend에 연결할 수 없습니다. Backend 서버가 실행 중인지 확인해 주세요.");
  } finally {
    submitButton.disabled = false;
  }
});
