// @vitest-environment jsdom
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import AddPost from "./AddPost";
import Preview from "../../components/Preview";
import apiInstance from "../../utils/axios";
import Toast from "../../plugin/toast";
import Swal from "sweetalert2";
import {
  changeValue,
  clickElement,
  flushAsync,
  renderElement,
  waitFor,
} from "../../test-utils";

vi.mock("../../utils/axios", () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
  },
  API_BASE: "http://localhost",
}));

vi.mock("../../plugin/useUserData", () => ({
  default: () => ({ user_id: 7, id: 7 }),
}));

vi.mock("../../plugin/toast", () => ({
  default: vi.fn(),
}));

vi.mock("sweetalert2", () => ({
  default: { fire: vi.fn() },
}));

vi.mock("../partials/header", () => ({ default: () => null }));
vi.mock("../partials/footer", () => ({ default: () => null }));

const mounted = [];
const originalScrollTo = window.scrollTo;
const draftKey = "Curious Chronicle_blog_draft_7";

function mountAddPost() {
  const result = renderElement(
    <MemoryRouter initialEntries={["/addpost/"]}>
      <Routes>
        <Route path="/addpost/" element={<AddPost />} />
        <Route path="/preview/" element={<Preview />} />
        <Route path="/posts/" element={<div>Posts page</div>} />
      </Routes>
    </MemoryRouter>
  );
  mounted.push(result.unmount);
  return result;
}

function updateEditor(container, html) {
  const editor = container.querySelector(".story-editor");
  act(() => {
    editor.innerHTML = html;
    editor.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

function chooseFile(container, file) {
  const input = container.querySelector('.cover-upload input[type="file"]');
  Object.defineProperty(input, "files", {
    value: [file],
    configurable: true,
  });
  act(() => {
    input.dispatchEvent(new Event("change", { bubbles: true }));
  });
}

beforeEach(() => {
  localStorage.clear();
  vi.clearAllMocks();
  apiInstance.get.mockResolvedValue({
    data: [{ id: 1, title: "Technology" }],
  });
  apiInstance.post.mockResolvedValue({
    data: { message: "Post Created Successfully", post_id: 99 },
  });
  apiInstance.patch.mockResolvedValue({ data: {} });
  window.scrollTo = vi.fn();
});

afterEach(() => {
  while (mounted.length > 0) {
    const unmount = mounted.pop();
    unmount();
  }
  localStorage.clear();
  window.scrollTo = originalScrollTo;
});

describe("AddPost", () => {
  it("restores a saved draft and renders sanitized rich content", async () => {
    localStorage.setItem(
      draftKey,
      JSON.stringify({
        title: "Saved title",
        slug: "saved-title",
        category: "1",
        tags: "news, tech",
        status: "Active",
        imagePreview: "data:image/png;base64,abc",
        content:
          '<div onclick="alert(1)">Draft <strong>body</strong></div>' +
          '<script>alert("xss")</script>',
      })
    );

    const { container } = mountAddPost();
    await flushAsync();

    expect(container.querySelector(".story-title").value).toBe("Saved title");
    expect(container.querySelector('[name="category"]').value).toBe("1");
    expect(container.querySelector('[name="tags"]').value).toBe("news, tech");
    expect(container.querySelector(".story-editor").innerHTML).toBe(
      "<p>Draft <strong>body</strong></p>"
    );
    expect(container.querySelector(".story-editor script")).toBeNull();
    expect(container.querySelector(".cover-preview").getAttribute("src")).toBe(
      "data:image/png;base64,abc"
    );
    expect(container.textContent).toContain("Draft Saved");
    expect(container.textContent).toContain("2 words");
    expect(
      Array.from(container.querySelectorAll(".status-tab")).find(
        (tab) => tab.textContent.trim() === "Active"
      ).className
    ).toContain("active");
  });

  it("saves the draft using sanitized editor content", async () => {
    const { container } = mountAddPost();
    await flushAsync();

    changeValue(container.querySelector(".story-title"), "Draft title");
    changeValue(container.querySelector('[name="category"]'), "1", "change");
    updateEditor(
      container,
      '<div>My <strong>draft</strong></div><script>alert("xss")</script>'
    );

    clickElement(container.querySelector(".draft-btn"));

    const saved = JSON.parse(localStorage.getItem(draftKey));
    expect(saved.title).toBe("Draft title");
    expect(saved.slug).toBe("draft-title");
    expect(saved.category).toBe("1");
    expect(saved.content).toBe("<p>My <strong>draft</strong></p>");
    expect(saved.content).not.toMatch(/script|onclick/i);
    expect(Toast).toHaveBeenCalledWith("success", "Draft saved");
    expect(container.textContent).toContain("2 words");
  });

  it("publishes sanitized content with the uploaded image and clears the draft", async () => {
    const { container } = mountAddPost();
    await flushAsync();

    localStorage.setItem(draftKey, JSON.stringify({ title: "Old draft" }));

    changeValue(container.querySelector(".story-title"), "My Story Title");
    expect(container.querySelector('[name="slug"]').value).toBe(
      "my-story-title"
    );
    changeValue(container.querySelector('[name="category"]'), "1", "change");
    changeValue(container.querySelector('[name="tags"]'), "news, tech");
    clickElement(
      Array.from(container.querySelectorAll(".status-tab")).find(
        (tab) => tab.textContent.trim() === "Active"
      )
    );
    updateEditor(
      container,
      '<p>Hello <strong>world</strong><script>alert("xss")</script></p>'
    );

    const file = new File(["cover"], "cover.png", { type: "image/png" });
    chooseFile(container, file);
    await waitFor(() => {
      expect(container.querySelector(".cover-preview")).not.toBeNull();
    });

    const form = container.querySelector("#create-post-form");
    act(() => {
      form.dispatchEvent(
        new Event("submit", { bubbles: true, cancelable: true })
      );
    });
    await flushAsync();

    expect(apiInstance.post).toHaveBeenCalledTimes(1);
    const [url, formData, options] = apiInstance.post.mock.calls[0];
    expect(url).toBe("author/dashboard/post-create/");
    expect(options.headers["Content-Type"]).toBe("multipart/form-data");
    expect(formData.get("title")).toBe("My Story Title");
    expect(formData.get("description")).toBe(
      "<p>Hello <strong>world</strong></p>"
    );
    expect(formData.get("tags")).toBe("news, tech");
    expect(formData.get("category")).toBe("1");
    expect(formData.get("post_status")).toBe("Active");
    expect(formData.get("image")).toBeInstanceOf(File);
    expect(formData.get("image").name).toBe("cover.png");
    expect(localStorage.getItem(draftKey)).toBeNull();
    expect(Swal.fire).toHaveBeenCalledWith({
      icon: "success",
      title: "Post published successfully",
    });
    expect(container.textContent).toContain("Posts page");
  });

  it("blocks publishing when the editor only contains empty markup", async () => {
    const { container } = mountAddPost();
    await flushAsync();

    changeValue(container.querySelector(".story-title"), "Empty story");
    changeValue(container.querySelector('[name="category"]'), "1", "change");
    chooseFile(
      container,
      new File(["cover"], "cover.png", { type: "image/png" })
    );
    updateEditor(container, "<p><br></p>");

    act(() => {
      container
        .querySelector("#create-post-form")
        .dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });
    await flushAsync();

    expect(apiInstance.post).not.toHaveBeenCalled();
    expect(Toast).toHaveBeenCalledWith(
      "error",
      "Please fill all required fields"
    );
  });

  it("opens a sanitized preview without publishing", async () => {
    const { container } = mountAddPost();
    await flushAsync();

    changeValue(container.querySelector(".story-title"), "Preview title");
    updateEditor(
      container,
      '<div onmouseover="alert(1)">Preview <em>body</em>' +
        '<script>alert("xss")</script></div>'
    );

    clickElement(container.querySelector(".preview-btn"));

    const previewContent = container.querySelector(".post-content");
    expect(previewContent).not.toBeNull();
    expect(previewContent.innerHTML).toBe("<p>Preview <em>body</em></p>");
    expect(previewContent.querySelector("script")).toBeNull();
    expect(container.querySelector("h1").textContent).toBe("Preview title");
    expect(apiInstance.post).not.toHaveBeenCalled();
  });
});
