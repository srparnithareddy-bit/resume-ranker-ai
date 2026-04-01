const form = document.getElementById("rank-form");
const fileInput = document.getElementById("resume-files");
const fileList = document.getElementById("file-list");
const statusText = document.getElementById("status-text");
const emptyState = document.getElementById("empty-state");
const resultsNode = document.getElementById("results");
const submitButton = document.querySelector(".primary-btn");
const sampleJdButton = document.getElementById("sample-jd-btn");
const sampleDataButton = document.getElementById("sample-data-btn");
const clearFilesButton = document.getElementById("clear-files-btn");
const demoNote = document.getElementById("demo-note");

const sampleJobDescription = `Frontend Developer

We are hiring a frontend developer for a startup product team. The ideal candidate has strong experience with React, TypeScript, JavaScript, HTML, CSS, responsive UI development, API integration, accessibility, performance optimization, and testing. Experience collaborating with designers in Figma and building polished user experiences is a plus.`;

const demoResumes = [
  {
    filename: "Aarav_Shah_Frontend_Engineer.txt",
    text: `Aarav Shah
Frontend Engineer

4+ years building React and TypeScript applications for SaaS products. Strong experience with JavaScript, HTML, CSS, responsive design, accessibility improvements, REST API integration, Jest testing, and performance tuning. Worked closely with Figma designs and product teams to ship polished dashboards and onboarding flows.`,
  },
  {
    filename: "Nisha_Verma_UI_Developer.txt",
    text: `Nisha Verma
UI Developer

3 years of frontend development using React, JavaScript, HTML, CSS, Tailwind, and component libraries. Built responsive landing pages and admin panels. Familiar with API integration and cross-browser support. Limited experience with TypeScript and automated testing, but strong visual design execution with Figma.`,
  },
  {
    filename: "Rahul_Mehta_Software_Engineer.txt",
    text: `Rahul Mehta
Software Engineer

Backend-focused engineer with Python, Django, SQL, and automation experience. Some exposure to JavaScript and internal dashboard maintenance, but most work has been APIs, data processing, and server-side systems. Minimal frontend testing and accessibility work.`,
  },
];

let loadedDemoResumes = [];

function renderFileList() {
  fileList.innerHTML = "";
  const uploadedFiles = Array.from(fileInput.files || []);
  const files = uploadedFiles.length ? uploadedFiles : loadedDemoResumes;

  if (!files.length) {
    demoNote.textContent = "";
  }

  files.forEach((file) => {
    const pill = document.createElement("div");
    pill.className = "file-pill";
    pill.textContent = file.name;
    fileList.appendChild(pill);
  });
}

async function fileToBase64(file) {
  if (file.base64) {
    return file.base64;
  }

  const arrayBuffer = await file.arrayBuffer();
  let binary = "";
  const bytes = new Uint8Array(arrayBuffer);
  const chunkSize = 0x8000;

  for (let i = 0; i < bytes.length; i += chunkSize) {
    const chunk = bytes.subarray(i, i + chunkSize);
    binary += String.fromCharCode.apply(null, chunk);
  }

  return btoa(binary);
}

function encodeTextToBase64(text) {
  return btoa(unescape(encodeURIComponent(text)));
}

function renderResults(rankings, summary) {
  resultsNode.innerHTML = "";
  emptyState.style.display = "none";
  statusText.textContent = summary;

  rankings.forEach((candidate) => {
    const card = document.createElement("article");
    card.className = "candidate-card";

    const strengths = (candidate.strengths || [])
      .map((item) => `<span class="tag positive">${item}</span>`)
      .join("");
    const gaps = (candidate.gaps || [])
      .map((item) => `<span class="tag negative">${item}</span>`)
      .join("");

    card.innerHTML = `
      <div class="candidate-top">
        <div>
          <div class="rank-chip">Rank #${candidate.rank}</div>
          <h3>${candidate.filename}</h3>
          <strong>${candidate.verdict}</strong>
        </div>
        <div class="score-chip">${candidate.score}/100</div>
      </div>
      <p>${candidate.reason}</p>
      <div class="tag-row">${strengths}</div>
      <div class="tag-row">${gaps}</div>
      <div class="breakdown">
        <div class="breakdown-card">
          <span>Keyword overlap</span>
          <strong>${candidate.match_breakdown.keyword_overlap ?? "n/a"}%</strong>
        </div>
        <div class="breakdown-card">
          <span>Semantic similarity</span>
          <strong>${candidate.match_breakdown.semantic_similarity ?? "n/a"}%</strong>
        </div>
        <div class="breakdown-card">
          <span>Role skill hits</span>
          <strong>${candidate.match_breakdown.role_keyword_hits ?? "n/a"}</strong>
        </div>
      </div>
    `;

    resultsNode.appendChild(card);
  });
}

fileInput.addEventListener("change", renderFileList);

sampleJdButton.addEventListener("click", () => {
  document.getElementById("job-description").value = sampleJobDescription;
  demoNote.textContent = "Sample frontend developer job description added.";
});

sampleDataButton.addEventListener("click", () => {
  loadedDemoResumes = demoResumes.map((item) => ({
    name: item.filename,
    filename: item.filename,
    base64: encodeTextToBase64(item.text),
  }));
  fileInput.value = "";
  renderFileList();
  demoNote.textContent = "3 demo resumes loaded. Click Rank Candidates to test the app.";
});

clearFilesButton.addEventListener("click", () => {
  loadedDemoResumes = [];
  fileInput.value = "";
  renderFileList();
  statusText.textContent = "Loaded files cleared. You can upload the next resumes now.";
  emptyState.style.display = "block";
  resultsNode.innerHTML = "";
  demoNote.textContent = "All loaded resumes have been removed.";
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const jobDescription = document.getElementById("job-description").value.trim();
  const uploadedFiles = Array.from(fileInput.files || []);
  const files = uploadedFiles.length ? uploadedFiles : loadedDemoResumes;

  if (files.length < 2 || files.length > 5) {
    statusText.textContent = "Please upload between 2 and 5 resumes.";
    return;
  }

  if (!jobDescription) {
    statusText.textContent = "Please add a job description before ranking.";
    return;
  }

  submitButton.disabled = true;
  submitButton.textContent = "Ranking...";
  statusText.textContent = "Analyzing resumes and comparing candidate fit...";

  try {
    const resumes = await Promise.all(
      files.map(async (file) => ({
        filename: file.name,
        content_base64: await fileToBase64(file),
      }))
    );

    const response = await fetch("/api/rank", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job_description: jobDescription, resumes }),
    });

    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || "Ranking failed.");
    }

    renderResults(payload.rankings, payload.summary);
  } catch (error) {
    emptyState.style.display = "block";
    resultsNode.innerHTML = "";
    statusText.textContent = error.message || "Something went wrong.";
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = "Rank Candidates";
  }
});
