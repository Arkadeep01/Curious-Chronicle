// @vitest-environment jsdom
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import EditPost from "./EditPost";
import apiInstance from "../../utils/axios";
import Toast from "../../plugin/toast";
import Swal from "sweetalert2";
import {
  changeValue,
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

vi.mock("../../plugin/toast", () => ({
  default: vi.fn(),
}));

vi.mock("sweetalert2", () => ({
  default: { fire: vi.fn() },
}));

vi.mock("../../store/auth", () => ({
  useAuthStore: (selector) => selector({ isLoggedIn: () => true }),
}));

vi.mock("../partials/header", () => ({ default: () => null }));
vi.mock("../partials/footer", () => ({ default: () => null }));

const mounted = [];

function mountEditPost() {
  const result = renderElement(
    <MemoryRouter initialEntries={["/edit-post/42/"]}>
      <Routes>
        <Route path="/edit-post/:id/" element={<EditPost />} />
        <Route path="/posts/" element={<div>Posts page</div>} />
        <Route path="/login" element={<div>Login page</div>} />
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

beforeEach(() => {
  vi.clearAllMocks();
  apiInstance.get.mockImplementation((url) => {
    if (url === "author/dashboard/post-detail/42/") {
      return Promise.resolve({
        data: {
          id: 42,
          title: "Loaded title",
          description:
            '<div onclick="alert(1)">Loaded <strong>body</strong></div>' +
            '<script>alert("xss")</script>',
          image: "/media/old-cover.png",
          category: { id: 2, title: "Science" },
          tags: "science",
          status: "Draft",
        },
      });
    }
    if (url === "post/category/list/") {
      return Promise.resolve({
        data: [
          { id: 2, title: "Science" },
          { id: 3, title: "Technology" },
        ],
      });
    }
    return Promise.reject(new Error(`Unexpected GET ${url}`));
  });
  apiInstance.patch.mockResolvedValue({
    data: { message: "Post Updated Successfully" },
  });
});

afterEach(() => {
  while (mounted.length > 0) {
    const unmount = mounted.pop();
    unmount();
  }
});

describe("EditPost", () => {
  it("loads post data into the shared editor with sanitized content", async () => {
    const { container } = mountEditPost();
    await flushAsync();

    expect(container.querySelector('[name="title"]').value).toBe("Loaded title");
    expect(container.querySelector('[name="category"]').value).toBe("2");
    expect(container.querySelector('[name="tags"]').value).toBe("science");
    const activeStatusTab = Array.from(container.querySelectorAll(".status-tab")).find(
      (tab) => tab.textContent.trim() === "Draft"
    );
    expect(activeStatusTab.className).toContain("active");
    expect(container.querySelector(".editor-toolbar")).not.toBeNull();
    expect(container.querySelector(".story-editor").innerHTML).toBe(
      "<p>Loaded <strong>body</strong></p>"
    );
    expect(container.querySelector(".story-editor script")).toBeNull();
    expect(container.querySelector('img[alt="Cover preview"]').getAttribute("src")).toMatch(
      /\/media\/old-cover\.png$/
    );
  });

  it("submits sanitized content, metadata, and a replacement cover image", async () => {
    const { container } = mountEditPost();
    await flushAsync();

    changeValue(container.querySelector('[name="title"]'), "Updated title");
    changeValue(
      container.querySelector('[name="category"]'),
      "3",
      "change"
    );
    changeValue(container.querySelector('[name="tags"]'), "science, updated");
    const activeTab = Array.from(container.querySelectorAll(".status-tab")).find(
      (tab) => tab.textContent.trim() === "Active"
    );
    act(() => { activeTab.dispatchEvent(new MouseEvent("click", { bubbles: true })); });
    updateEditor(
      container,
      '<div>Updated <em>body</em><script>alert("xss")</script></div>'
    );

    const fileInput = container.querySelector('input[type="file"]');
    const file = new File(["new-cover"], "new-cover.png", { type: "image/png" });
    Object.defineProperty(fileInput, "files", {
      value: [file],
      configurable: true,
    });
    act(() => {
      fileInput.dispatchEvent(new Event("change", { bubbles: true }));
    });
    await waitFor(() => {
      expect(container.querySelector('img[alt="Cover preview"]').getAttribute("src")).toMatch(
        /^data:image\/png/
      );
    });

    act(() => {
      container
        .querySelector("form")
        .dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });
    await flushAsync();

    expect(apiInstance.patch).toHaveBeenCalledTimes(1);
    const [url, formData, options] = apiInstance.patch.mock.calls[0];
    expect(url).toBe("author/dashboard/post-detail/42/");
    expect(options.headers["Content-Type"]).toBe("multipart/form-data");
    expect(formData.get("title")).toBe("Updated title");
    expect(formData.get("description")).toBe(
      "<p>Updated <em>body</em></p>"
    );
    expect(formData.get("tags")).toBe("science, updated");
    expect(formData.get("category")).toBe("3");
    expect(formData.get("post_status")).toBe("Active");
    expect(formData.get("image")).toBeInstanceOf(File);
    expect(formData.get("image").name).toBe("new-cover.png");
    expect(Swal.fire).toHaveBeenCalledWith({
      icon: "success",
      title: "Post updated successfully",
    });
    expect(container.textContent).toContain("Posts page");
  });

  it("rejects empty editor content before calling the API", async () => {
    const { container } = mountEditPost();
    await flushAsync();

    updateEditor(container, "<p><br></p>");

    act(() => {
      container
        .querySelector("form")
        .dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });
    await flushAsync();

    expect(apiInstance.patch).not.toHaveBeenCalled();
    expect(Toast).toHaveBeenCalledWith(
      "error",
      "Title and description required"
    );
  });
});
