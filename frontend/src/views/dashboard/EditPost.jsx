import { useEffect, useState, useRef } from "react";
import { CalendarDays, Clock12, Image, PenTool } from "lucide-react";
import Header from "../partials/header";
import Footer from "../partials/footer";
import { useNavigate, useParams } from "react-router-dom";

import apiInstance from "../../utils/axios";
import { getMediaUrl, withImageFallback, DEFAULT_POST_IMAGE } from "../../utils/media";
import { sanitizeContent } from "../../utils/sanitizeContent";
import BlogEditor from "../../components/editor/BlogEditor";
import AIAssistantPanel from "../../components/ai/AIAssistantPanel";
import Toast from "../../plugin/toast";
import Swal from "sweetalert2";
import { useAuthStore } from "../../store/auth";

function EditPost() {
  const [post, setEditPost] = useState({
    image: null,
    title: "",
    description: "",
    category: "",
    tags: "",
    status: "Active",
  });

  const [imagePreview, setImagePreview] = useState("");
  const [categoryList, setCategoryList] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isInitialLoading, setIsInitialLoading] = useState(true);
  const [wordCount, setWordCount] = useState(0);
  const [aiWritingAction, setAiWritingAction] = useState("phrase");
  const [aiWritingSelection, setAiWritingSelection] = useState(null);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [assistantTab, setAssistantTab] = useState("title");

  const navigate = useNavigate();
  const { id } = useParams();
  const isLoggedIn = useAuthStore((state) => state.isLoggedIn());
  const editorDomId = `edit-post-editor-${id || "new"}`;

  const editorRef = useRef(null);

  useEffect(() => {
    if (!isLoggedIn) {
      navigate("/login");
    }
  }, [isLoggedIn, navigate]);

  useEffect(() => {
    let ignore = false;

    const loadData = async () => {
      try {
        const [postRes, catRes] = await Promise.all([
          apiInstance.get(`author/dashboard/post-detail/${id}/`),
          apiInstance.get("post/category/list/"),
        ]);

        if (!ignore) {
          const description = sanitizeContent(postRes.data?.description || "");
          setEditPost({
            ...postRes.data,
            description,
            category: postRes.data?.category?.id || "",
          });
          setCategoryList(catRes.data);
          const plain = description.replace(/<[^>]*>/g, " ").replace(/&nbsp;/g, " ").replace(/\s+/g, " ").trim();
          setWordCount(plain ? plain.split(/\s+/).length : 0);
        }
      } catch (err) {
        console.error(err);
        if (err.response?.status === 401) {
          navigate("/login");
        } else {
          Toast("error", "Failed to load data");
        }
      } finally {
        if (!ignore) setIsInitialLoading(false);
      }
    };

    if (isLoggedIn && id) loadData();

    return () => {
      ignore = true;
    };
  }, [isLoggedIn, id, navigate]);


  const handleChange = (e) => {
    setEditPost((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const handleEditorChange = (description) => {
    setEditPost((prev) => ({
      ...prev,
      description,
    }));
  };

  const handleUseAITitle = (title) => {
    setEditPost((prev) => ({
      ...prev,
      title,
    }));
  };

  const handleAIAssist = (context) => {
    const action = context?.action || "phrase";
    setAiWritingAction(action);
    setAiWritingSelection(context?.selection || null);
    setAssistantTab("writing");
    setAssistantOpen(true);
  };

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (!file) return;

    setEditPost((prev) => ({
      ...prev,
      image: file,
      }));

    const reader = new FileReader();
    reader.onloadend = () => setImagePreview(reader.result);
    reader.readAsDataURL(file);
  };

  const handleUpdatePost = async (e) => {
    e.preventDefault();

    const editorContent =
      editorRef.current?.getContent() ?? sanitizeContent(post.description || "");
    const editorPlainText = editorRef.current?.getPlainText() ?? "";

    if (!post.title?.trim() || !editorPlainText.trim()) {
      Toast("error", "Title and description required");
      return;
    }

    try {
      setIsLoading(true);

      const formData = new FormData();
      formData.append("title", post.title);
      formData.append("description", editorContent);
      formData.append("tags", post.tags || "");
      formData.append("category", post.category?.id || post.category || "");
      formData.append("post_status", post.status || "Active");

      if (post.image instanceof File) {
        formData.append("image", post.image);
      }

      await apiInstance.patch(`author/dashboard/post-detail/${id}/`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });

      Swal.fire({
        icon: "success",
        title: "Post updated successfully",
      });

      navigate("/posts/");
    } catch (err) {
      console.error(err);
      Toast("error", "Update failed");
    } finally {
      setIsLoading(false);
    }
  };

  const selectedCategory = categoryList.find(
    (category) => String(category.id) === String(post.category),
  );
  const categoryTitle =
    selectedCategory?.title ||
    (typeof post.category === "object" ? post.category?.title : "") ||
    "";

  return (
    <>
      <Header />

      <div className="write-page">
        <section className="write-shell">
          <div className="write-navbar">
            <div className="write-left">
              <div className="write-page-heading">
                <h1 className="write-page-title">Edit post</h1>
                <p className="write-status">
                  {isInitialLoading ? "Loading post..." : "Update your article details and publish when ready."}
                </p>
              </div>
            </div>

            <div className="write-actions">
              <button type="button" className="draft-btn" onClick={() => navigate("/posts/")}>
                Back to posts
              </button>
              <button type="submit" form="edit-post-form" className="publish-btn" disabled={isLoading || isInitialLoading}>
                {isLoading ? "Updating..." : "Update post"}
              </button>
            </div>
          </div>

          {isInitialLoading ? (
            <div className="editor-loading-skeleton" aria-label="Loading editor">
              <div className="editor-skeleton-main">
                <div className="skeleton-block skeleton-cover" />
                <div className="skeleton-block skeleton-title" />
                <div className="skeleton-block skeleton-toolbar" />
                <div className="skeleton-block skeleton-line" />
                <div className="skeleton-block skeleton-line" />
                <div className="skeleton-block skeleton-line short" />
              </div>
              <div className="editor-skeleton-side">
                <div className="skeleton-block skeleton-panel" />
              </div>
            </div>
          ) : (
            <div className="write-container">
              <div className="write-grid">
                <div className="contentEditable">
                  <form id="edit-post-form" onSubmit={handleUpdatePost}>
                    <BlogEditor
                      ref={editorRef}
                      editorId={editorDomId}
                      value={post.description}
                      onChange={handleEditorChange}
                      onWordCountChange={setWordCount}
                      onAIAssist={handleAIAssist}
                      editorClassName="story-editor"
                      placeholder="Tell your story..."
                      ariaLabel="Post description"
                      beforeEditor={
                        <>
                          <div className="editor-cover-block">
                            <label className="cover-upload">
                              {imagePreview || post.image ? (
                                <img src={imagePreview || getMediaUrl(post.image) || DEFAULT_POST_IMAGE} alt="Cover preview" className="cover-preview" onError={(e) => { if (!imagePreview) withImageFallback(e, DEFAULT_POST_IMAGE); }} />
                              ) : (
                                <>
                                  <div className="cover-icon"><Image /></div>
                                  <h4>Add a cover image</h4>
                                  <p>Drag & drop or click to upload (1600x840 recommended)</p>
                                </>
                              )}
                              <input type="file" hidden onChange={handleFileChange} />
                            </label>
                          </div>

                          <div className="editor-title-row">
                            <textarea rows="1" name="title" className="story-title" placeholder="An untitled story..." value={post.title || ""} onChange={handleChange} />
                            <button type="button" className="ai-btn ai-btn-secondary editor-inline-ai-btn" onClick={() => { setAssistantTab("title"); setAssistantOpen(true); }}>
                              Generate title with AI
                            </button>
                          </div>

                          <div className="story-meta">
                            <span style={{ color: "#818cf8" }}><CalendarDays /> {new Date().toDateString()}</span>
                            <span style={{ color: "#a78bfa" }}><Clock12 /> {Math.max(1, Math.ceil(wordCount / 200))} min read</span>
                            <span style={{ color: "#c084fc" }}><PenTool /> {wordCount} {wordCount === 1 ? "word" : "words"}</span>
                          </div>
                        </>
                      }
                    />
                  </form>

                  <AIAssistantPanel
                    open={assistantOpen}
                    onClose={() => { setAssistantOpen(false); }}
                    tab={assistantTab}
                    onTabChange={setAssistantTab}
                    title={post.title || ""}
                    category={categoryTitle}
                    keywords={post.tags || ""}
                    getContent={() => editorRef.current?.getPlainText?.() || ""}
                    onUseTitle={handleUseAITitle}
                    editorRef={editorRef}
                    writingSelection={aiWritingSelection}
                    writingAction={aiWritingAction}
                    postId={id}
                  />
                </div>

                <div className="write-sidebar">
                  <div className="sidebar-card">
                    <h4>Post settings</h4>
                    <div className="status-tabs">
                      <button type="button" className={`status-tab ${post.status === "Draft" ? "active" : ""}`} onClick={() => setEditPost((prev) => ({ ...prev, status: "Draft" }))}>Draft</button>
                      <button type="button" className={`status-tab ${post.status === "Disabled" ? "active" : ""}`} onClick={() => setEditPost((prev) => ({ ...prev, status: "Disabled" }))}>Disabled</button>
                      <button type="button" className={`status-tab ${post.status === "Active" ? "active" : ""}`} onClick={() => setEditPost((prev) => ({ ...prev, status: "Active" }))}>Active</button>
                    </div>
                    <div className="setting-block">
                      <label className="setting-label">Category</label>
                      <div className="input-shell">
                        <select name="category" value={post.category || ""} onChange={handleChange} className="setting-input">
                          <option value="">Select category</option>
                          {categoryList.map((c) => (<option key={c.id} value={c.id}>{c.title}</option>))}
                        </select>
                      </div>
                    </div>
                    <div className="setting-block">
                      <label className="setting-label">Tags</label>
                      <div className="input-shell">
                        <input type="text" name="tags" className="setting-input" placeholder="health, medicine, fitness" value={post.tags || ""} onChange={handleChange} />
                      </div>
                      <p className="field-note">Separate tags with commas.</p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}
        </section>
      </div>

      <Footer />
    </>
  );
}

export default EditPost;
