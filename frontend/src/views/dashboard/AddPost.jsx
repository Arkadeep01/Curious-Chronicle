import React, { useEffect, useState, useRef } from "react";
import {
  Image,
  CalendarDays,
  Clock12,
  PenTool,
} from "lucide-react";
import { useNavigate, useLocation } from "react-router-dom";
import Header from "../partials/header";
import Footer from "../partials/footer";

import apiInstance from "../../utils/axios";
import { sanitizeContent } from "../../utils/sanitizeContent";
import BlogEditor from "../../components/editor/BlogEditor";
import AITitleGenerator from "../../components/ai/AITitleGenerator";
import AIWritingAssistant from "../../components/ai/AIWritingAssistant";
import AIImageGenerator from "../../components/ai/AIImageGenerator";
import AIAssistantPanel from "../../components/ai/AIAssistantPanel";
import useUserData from "../../plugin/useUserData";
import Toast from "../../plugin/toast";
import Swal from "sweetalert2";

const slugifyTitle = (value) =>
  value
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");

function AddPost() {
  const location = useLocation();
  const [post, setCreatePost] = useState({
    image: null,
    ai_image_id: null,
    title: "",
    slug: "",
    content: "",
    category: "",
    tags: "",
    status: "Draft",
  });

  const [imagePreview, setImagePreview] = useState("");
  const [categoryList, setCategoryList] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isDraftSaved, setIsDraftSaved] = useState(false);
  const [lastSavedTime, setLastSavedTime] = useState(new Date());
  const [wordCount, setWordCount] = useState(0);
  const [aiWritingAction, setAiWritingAction] = useState("phrase");
  const [aiWritingSelection, setAiWritingSelection] = useState(null);
  const [aiImageOpen, setAiImageOpen] = useState(false);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [assistantTab, setAssistantTab] = useState('title');

  const user = useUserData();
  const userId = user?.user_id || user?.id;
  const navigate = useNavigate();

  const [currentTime, setCurrentTime] = useState(() => Date.now());
  const editorRef = useRef(null);

  const getEditorContent = () =>
    editorRef.current?.getContent() ?? sanitizeContent(post.content || "");

  const handleEditorChange = (content) => {
    setCreatePost((prev) => ({
      ...prev,
      content,
    }));
  };

  const handleSaveDraft = () => {
    if (!userId) return;

    const draftKey = `Curious Chronicle_blog_draft_${userId}`;

    const draftData = {
      title: post.title,
      slug: post.slug,
      category: post.category,
      tags: post.tags,
      status: post.status,
      imagePreview,
      content: getEditorContent(),
    };

    localStorage.setItem(draftKey, JSON.stringify(draftData));

    setIsDraftSaved(true);
    setLastSavedTime(new Date());
    Toast("success", "Draft saved");
  };

  useEffect(() => {
    if (!userId) return;

    const draftKey = `Curious Chronicle_blog_draft_${userId}`;
    const savedDraft = localStorage.getItem(draftKey);

    if (savedDraft) {
      let parsedDraft = null;
      try {
        parsedDraft = JSON.parse(savedDraft);
      } catch {
        parsedDraft = null;
      }

      if (!parsedDraft) return;

      const restoredContent = sanitizeContent(parsedDraft.content || "");

      /* eslint-disable-next-line react-hooks/set-state-in-effect */
      setCreatePost((prev) => ({
        ...prev,
        title: parsedDraft.title || "",
        slug: parsedDraft.slug || "",
        category: parsedDraft.category || "",
        tags: parsedDraft.tags || "",
        status: parsedDraft.status || "Draft",
        content: restoredContent,
      }));

      setImagePreview(parsedDraft.imagePreview || "");
      setIsDraftSaved(true);
    }
  }, [userId]);

  useEffect(() => {
    const interval = setInterval(() => {
      setCurrentTime(Date.now());
    }, 60000);

    let ignore = false;
    const fetchCategory = async () => {
      try {
        const response = await apiInstance.get("post/category/list/");

        if (!ignore) {
          setCategoryList(response.data);
        }
      } catch (err) {
        console.error(err);

        Toast("error", "Failed to load categories");
      }
    };
    fetchCategory();
    return () => {
      clearInterval(interval);
      ignore = true;
    };
  }, []);

  const handleCreatePostChange = (e) => {
    const { name, value } = e.target;
    setCreatePost((prev) => {
      const updated = {
        ...prev,
        [name]: value,
      };
      if (name === "title") {
        updated.slug = slugifyTitle(value);
      }
      return updated;
    });
  };

  const handleUseAITitle = (title) => {
    setCreatePost((prev) => ({
      ...prev,
      title,
      slug: slugifyTitle(title),
    }));
  };

  const handleAIAssist = (context) => {
    const action = context?.action || 'phrase';
    setAiWritingAction(action);
    setAiWritingSelection(context?.selection || null);
    setAssistantTab('writing');
    setAssistantOpen(true);
  };

  const handleUseAIImage = (img) => {
    if (!img?.url) return;
    setImagePreview(img.url);
    setCreatePost((prev) => ({ ...prev, image: null, ai_image_id: img.id }));
  };

  const handleFileChange = (e) => {
    const file = e.target.files[0];

    if (!file) return;
    setCreatePost((prev) => ({
      ...prev,
      image: file,
      ai_image_id: null,
    }));

    const reader = new FileReader();
    reader.onloadend = () => {
      setImagePreview(reader.result);
    };
    reader.readAsDataURL(file);
  };

  const handleCreatePost = async (e) => {
    e.preventDefault();
    const editorContent = getEditorContent();
    const editorPlainText = editorRef.current?.getPlainText() ?? "";

    if (!userId) {
      Toast("error", "You must be logged in");
      return;
    }
    if (
      !post.title ||
      !editorPlainText.trim() ||
      (!post.image && !post.ai_image_id) ||
      !post.category
    ) {
      Toast("error", "Please fill all required fields");
      return;
    }

    try {
      setIsLoading(true);
      const formData = new FormData();
      formData.append("title", post.title);
      if (post.image instanceof File) {
        formData.append("image", post.image);
      } else if (post.ai_image_id) {
        formData.append("ai_image_id", post.ai_image_id);
      }
      formData.append("description", editorContent);
      formData.append("tags", post.tags);
      formData.append("category", post.category);
      formData.append("post_status", post.status);

      await apiInstance.post("author/dashboard/post-create/", formData, {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      });

      localStorage.removeItem(`Curious Chronicle_blog_draft_${userId}`);

      Swal.fire({
        icon: "success",
        title: "Post published successfully",
      });
      navigate("/posts/");
    } catch (err) {
      console.error(err);
      Toast("error", "Failed to create post");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (!location.state?.message) return;

    Toast("success", location.state.message);

    const timer = setTimeout(() => {
      window.scrollTo({
        top: 0,
        behavior: "smooth",
      });
    }, 100);

    navigate(location.pathname, {
      replace: true,
      state: {},
    });

    return () => clearTimeout(timer);
  }, [location.state, location.pathname, navigate]);

  useEffect(() => {
    const timer = setTimeout(() => {
      window.scrollTo(0, 0);
    }, 300);

    return () => clearTimeout(timer);
  }, []);

  const selectedCategory = categoryList.find(
    (category) => String(category.id) === String(post.category),
  );

  return (
    <>
      <Header />

      <div className="write-page">
        {/* OUTER CONTAINER */}
        <section className="write-shell">
          {/* NAVBAR */}
          <div className="write-navbar">
            <div className="write-left">
              <div className="write-status">
                {isDraftSaved ? "Draft Saved" : "Draft Not Saved"} ·{" "}
                {(() => {
                  const now = new Date(currentTime);

                  const diffInMinutes = Math.floor(
                    (now - lastSavedTime) / 1000 / 60,
                  );

                  const diffInHours = Math.floor(diffInMinutes / 60);

                  if (diffInMinutes < 1) {
                    return "just now";
                  }

                  if (diffInMinutes === 1) {
                    return "1 min ago";
                  }

                  if (diffInMinutes < 60) {
                    return `${diffInMinutes} mins ago`;
                  }

                  if (diffInHours === 1) {
                    return "1 hour ago";
                  }

                  return `${diffInHours} hours ago`;
                })()}
              </div>
            </div>

            <div className="write-actions">
              <button
                type="button"
                className="preview-btn"
                onClick={() => {
                  navigate("/preview", {
                    state: {
                      post: {
                        ...post,
                        content: getEditorContent(),
                      },
                      imagePreview,
                    },
                  });
                }}
              >
                Preview
              </button>
              <button
                type="button"
                className="draft-btn"
                onClick={handleSaveDraft}
              >
                Save draft
              </button>

              <button
                type="submit"
                form="create-post-form"
                className="publish-btn"
                disabled={isLoading || !userId}
              >
                {isLoading ? "Publishing..." : "Publish"}
              </button>
            </div>
          </div>

          {/* MAIN */}
          <div className="write-container">
            <div className="write-grid">
              {/* LEFT SIDE */}
              <div className="contentEditable">
                <form id="create-post-form" onSubmit={handleCreatePost}>
                  <BlogEditor
                    ref={editorRef}
                    editorId={userId ? `add-post-${userId}` : "add-post"}
                    value={post.content}
                    onChange={handleEditorChange}
                    onWordCountChange={setWordCount}
                    onAIAssist={handleAIAssist}
                    editorClassName="story-editor"
                    placeholder="Tell your story..."
                    ariaLabel="Story content"
                    beforeEditor={
                      <>
                        <label className="cover-upload">
                          {imagePreview ? (
                            <img
                              src={imagePreview}
                              alt=""
                              className="cover-preview"
                            />
                          ) : (
                            <>
                              <div className="cover-icon">
                                {" "}
                                <Image />{" "}
                              </div>
                              <h4>Add a cover image</h4>
                              <p>
                                Drag & drop or click to upload · 1600×840
                                recommended
                              </p>
                            </>
                          )}
                          <input
                            type="file"
                            hidden
                            onChange={handleFileChange}
                          />
                        </label>

                        {/* TITLE */}
                        <textarea
                          rows="1"
                          type="text"
                          name="title"
                          className="story-title"
                          placeholder="An untitled story..."
                          value={post.title}
                          onChange={handleCreatePostChange}
                        />

                        <AITitleGenerator
                          existingTitle={post.title}
                          getContent={() =>
                            editorRef.current?.getPlainText() ?? ""
                          }
                          category={selectedCategory?.title || ""}
                          keywords={post.tags}
                          onUseTitle={handleUseAITitle}
                        />
                        <div style={{marginTop:12, display:'flex', gap:8, flexWrap:'wrap'}}>
                          <button type="button" className="ai-btn ai-btn-secondary" onClick={() => { setAssistantTab('title'); setAssistantOpen(true); }}>Open AI Assistant</button>
                          <button type="button" className="ai-btn ai-btn-secondary" onClick={() => setAiImageOpen((v)=>!v)}>Generate cover image with AI</button>
                        </div>

                        {/* META */}
                        <div className="story-meta">
                          <span style={{ color: "#818cf8" }}>
                            <CalendarDays /> {new Date().toDateString()}
                          </span>
                          <span style={{ color: "#a78bfa" }}>
                            <Clock12 /> {Math.max(1, Math.ceil(wordCount / 200))}{" "}
                            min read{" "}
                          </span>
                          <span style={{ color: "#c084fc" }}>
                            <PenTool /> {wordCount} words
                          </span>
                        </div>
                      </>
                    }
                  />
                </form>

                {aiImageOpen ? (
                  <AIImageGenerator
                    title={post.title}
                    category={selectedCategory?.title || ""}
                    getContent={() => editorRef.current?.getPlainText?.() || ""}
                    isOpen={aiImageOpen}
                    onClose={() => setAiImageOpen(false)}
                    onUseImage={handleUseAIImage}
                  />
                ) : null}
                <AIAssistantPanel
                  open={assistantOpen}
                  onClose={() => { setAssistantOpen(false); }}
                  tab={assistantTab}
                  onTabChange={setAssistantTab}
                  title={post.title}
                  category={selectedCategory?.title || ''}
                  keywords={post.tags}
                  getContent={() => editorRef.current?.getPlainText?.() || ''}
                  onUseTitle={handleUseAITitle}
                  editorRef={editorRef}
                  writingSelection={aiWritingSelection}
                  writingAction={aiWritingAction}
                  onUseImage={handleUseAIImage}
                />
              </div>

              {/* SIDEBAR */}
              <div className="write-sidebar">
                {/* SETTINGS */}
                <div className="sidebar-card">
                  <h4>Post settings</h4>

                  {/* STATUS */}
                  <div className="status-tabs">
                    <button
                      type="button"
                      className={`status-tab ${
                        post.status === "Draft" ? "active" : ""
                      }`}
                      onClick={() =>
                        setCreatePost((prev) => ({
                          ...prev,
                          status: "Draft",
                        }))
                      }
                    >
                      Draft
                    </button>

                    <button
                      type="button"
                      className={`status-tab ${
                        post.status === "Disabled" ? "active" : ""
                      }`}
                      onClick={() =>
                        setCreatePost((prev) => ({
                          ...prev,
                          status: "Disabled",
                        }))
                      }
                    >
                      Disabled
                    </button>

                    <button
                      type="button"
                      className={`status-tab ${
                        post.status === "Active" ? "active" : ""
                      }`}
                      onClick={() =>
                        setCreatePost((prev) => ({
                          ...prev,
                          status: "Active",
                        }))
                      }
                    >
                      Active
                    </button>
                  </div>

                  {/* SLUG */}
                  <div className="setting-group">
                    <label>URL slug</label>

                    <input
                      type="text"
                      name="slug"
                      className="setting-input"
                      value={post.slug}
                      onChange={handleCreatePostChange}
                    />
                  </div>

                  {/* CATEGORY */}
                  <div className="setting-group">
                    <label>Category</label>

                    <select
                      name="category"
                      className="setting-input"
                      value={post.category}
                      onChange={handleCreatePostChange}
                    >
                      <option value="">Select category</option>

                      {categoryList.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.title}
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* TAGS */}
                  <div className="setting-group">
                    <label>Tags</label>

                    <input
                      type="text"
                      name="tags"
                      className="setting-input"
                      placeholder="design, tech..."
                      value={post.tags}
                      onChange={handleCreatePostChange}
                    />
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>
      </div>

      <Footer />
    </>
  );
}

export default AddPost;
