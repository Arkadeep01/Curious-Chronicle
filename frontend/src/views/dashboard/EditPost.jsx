import { useEffect, useState, useRef } from "react";
import Header from "../partials/header";
import Footer from "../partials/footer";
import { useNavigate, useParams } from "react-router-dom";

import apiInstance from "../../utils/axios";
import { getMediaUrl } from "../../utils/media";
import { sanitizeContent } from "../../utils/sanitizeContent";
import BlogEditor from "../../components/editor/BlogEditor";
import AITitleGenerator from "../../components/ai/AITitleGenerator";
import AIWritingAssistant from "../../components/ai/AIWritingAssistant";
import AIImageGenerator from "../../components/ai/AIImageGenerator";
import AIAssistantPanel from "../../components/ai/AIAssistantPanel";
import Toast from "../../plugin/toast";
import Swal from "sweetalert2";
import { useAuthStore } from "../../store/auth";

function EditPost() {
  const [post, setEditPost] = useState({
    image: null,
    ai_image_id: null,
    title: "",
    description: "",
    category: "",
    tags: "",
    status: "Active",
  });

  const [imagePreview, setImagePreview] = useState("");
  const [categoryList, setCategoryList] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [aiWritingAction, setAiWritingAction] = useState("phrase");
  const [aiWritingSelection, setAiWritingSelection] = useState(null);
  const [aiImageOpen, setAiImageOpen] = useState(false);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [assistantTab, setAssistantTab] = useState('title');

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
          setEditPost({
            ...postRes.data,
            description: sanitizeContent(postRes.data?.description || ""),
            category: postRes.data?.category?.id || "",
          });
          setCategoryList(catRes.data);
        }
      } catch (err) {
        console.error(err);
        if (err.response?.status === 401) {
          navigate("/login");
        } else {
          Toast("error", "Failed to load data");
        }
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
    const action = context?.action || 'phrase';
    setAiWritingAction(action);
    setAiWritingSelection(context?.selection || null);
    setAssistantTab('writing');
    setAssistantOpen(true);
  };

  const handleUseAIImage = (img) => {
    if (!img?.url) return;
    setImagePreview(img.url);
    setEditPost((prev) => ({ ...prev, image: null, ai_image_id: img.id }));
  };

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (!file) return;

    setEditPost((prev) => ({
      ...prev,
      image: file,
      ai_image_id: null,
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
      } else if (post.ai_image_id) {
        formData.append("ai_image_id", post.ai_image_id);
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

      <section className="py-5">
        <div className="container">
          <div className="bg-primary text-white p-4 rounded mb-4">
            <h2>Update Chronicle Post</h2>
            <p>Edit your article details</p>
          </div>

          <form onSubmit={handleUpdatePost}>
            {/* Preview */}
            <img
              src={imagePreview || getMediaUrl(post.image, "/images/default.png")}
              className="mb-3 w-100 rounded"
              style={{ height: 300, objectFit: "cover" }}
              alt="preview"
            />

            {/* Image */}
            <input
              type="file"
              className="form-control mb-3"
              onChange={handleFileChange}
            />

            {/* Title */}
            <input
              name="title"
              value={post.title || ""}
              onChange={handleChange}
              className="form-control mb-3"
              placeholder="Title"
            />

            <AITitleGenerator
              existingTitle={post.title || ""}
              getContent={() => editorRef.current?.getPlainText() ?? ""}
              category={categoryTitle}
              keywords={post.tags || ""}
              onUseTitle={handleUseAITitle}
            />

            <div style={{ marginTop: 12, marginBottom: 12, display:'flex', gap:8, flexWrap:'wrap' }}>
              <button type="button" className="ai-btn ai-btn-secondary" onClick={() => { setAssistantTab('title'); setAssistantOpen(true); }}>Open AI Assistant</button>
              <button type="button" className="ai-btn ai-btn-secondary" onClick={() => setAiImageOpen((v) => !v)}>
                Generate cover image with AI
              </button>
            </div>
            {aiImageOpen ? (
              <AIImageGenerator
                title={post.title || ""}
                category={categoryTitle}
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
              title={post.title || ''}
              category={categoryTitle}
              keywords={post.tags || ''}
              getContent={() => editorRef.current?.getPlainText?.() || ''}
              onUseTitle={handleUseAITitle}
              editorRef={editorRef}
              writingSelection={aiWritingSelection}
              writingAction={aiWritingAction}
              onUseImage={handleUseAIImage}
            />

            {/* Category */}
            <select
              name="category"
              value={post.category || ""}
              onChange={handleChange}
              className="form-select mb-3"
            >
              <option value="">Select Category</option>
              {categoryList.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.title}
                </option>
              ))}
            </select>

            {/* Description */}
            <div className="edit-post-editor-wrapper">
              <label className="edit-post-label" htmlFor={editorDomId}>
                Post Description
              </label>

              <BlogEditor
                ref={editorRef}
                editorId={editorDomId}
                value={post.description}
                onChange={handleEditorChange}
                onAIAssist={handleAIAssist}
                editorClassName="edit-post-html-editor"
                placeholder="Write your post content..."
                ariaLabel="Post description"
              />

            </div>

            {/* Tags */}
            <input
              name="tags"
              className="form-control mb-3"
              value={post.tags || ""}
              onChange={handleChange}
            />

            {/* Status */}
            <select
              name="status"
              value={post.status || "Active"}
              onChange={handleChange}
              className="form-select mb-3"
            >
              <option value="Active">Active</option>
              <option value="Draft">Draft</option>
              <option value="Disabled">Disabled</option>
            </select>

            {/* Submit */}
            <button
              className={`btn w-100 ${isLoading ? "btn-secondary" : "btn-warning"}`}
              disabled={isLoading}
            >
              {isLoading ? "Updating..." : "Update Post"}
            </button>
          </form>
        </div>
      </section>

      <Footer />
    </>
  );
}

export default EditPost;
