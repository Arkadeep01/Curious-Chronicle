import { Link, useNavigate } from "react-router-dom";
import moment from "moment";
import { getMediaUrl, withImageFallback, DEFAULT_POST_IMAGE } from "../utils/media";

const cleanText = (html = "") =>
  html.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();

const formatCardDate = (value) => (value ? moment(value).format("MMM D") : "--");

const getCategoryBadgeClass = (category) => {
  const value = (category?.slug || category?.title || "").toLowerCase().trim();
  if (!value) return "cat-general";
  if (value.includes("science")) return "cat-science";
  if (value.includes("technology") || value.includes("tech")) return "cat-technology";
  if (value.includes("business")) return "cat-business";
  if (value.includes("culture")) return "cat-culture";
  if (value.includes("travel")) return "cat-travel";
  if (value.includes("food")) return "cat-food";
  if (value.includes("lifestyle")) return "cat-lifestyle";
  if (value.includes("health")) return "cat-health";
  return "cat-general";
};

const authorName = (post) => post?.profile?.full_name || post?.user?.full_name || "Curious Chronicle Team";
const authorBio = (post) => {
  const bio = (post?.profile?.bio || "").trim();
  return bio ? `Author | ${bio}` : "Author";
};

function AuthorBlock({ post, onAuthorNavigate }) {
  return (
    <div className="trending-author-wrapper">
      <span
        className="trending-author clickable-author"
        role="link"
        tabIndex={0}
        onClick={(e) => onAuthorNavigate(e, post?.profile?.id)}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            onAuthorNavigate(e, post?.profile?.id);
          }
        }}
      >
        {authorName(post)}
      </span>
      <div className="trending-author-bio">{authorBio(post)}</div>
    </div>
  );
}

function MetaBar({ post, className = "" }) {
  return (
    <div className={`story-meta-bar ${className}`.trim()}>
      <span className="story-meta-item" title="Views">
        <span className="story-meta-icon" aria-hidden="true">👁</span>
        <span>{post?.views ?? 0}</span>
      </span>
      <span className="story-meta-item story-meta-date">
        <span className="story-meta-icon" aria-hidden="true">📅</span>
        <span>{formatCardDate(post?.date)}</span>
      </span>
    </div>
  );
}

function FeaturedHorizontalCard({ post, navigate, onAuthorNavigate, className = "" }) {
  return (
    <article className={`trending-hero-card ${className}`.trim()} onClick={() => navigate(`/post/${post.slug}/`)}>
      <div className="row g-0 align-items-stretch trending-hero-row">
        <div className="col-lg-6 trending-hero-media-col">
          <div className="image-glass-wrapper trending-hero-media">
            <img src={getMediaUrl(post.image) || DEFAULT_POST_IMAGE} alt={post.title} className="trending-hero-image" loading="lazy" decoding="async" onError={(e) => withImageFallback(e, DEFAULT_POST_IMAGE)} />
          </div>
        </div>
        <div className="col-lg-6 trending-hero-content-col">
          <div className="trending-hero-body">
            <div className={`trending-badge ${getCategoryBadgeClass(post.category)}`}>{post.category?.title || "Featured"}</div>
            <h3 className="trending-hero-title">{post.title}</h3>
            <p className="trending-hero-description">
              {cleanText(post.description).slice(0, 180)}{cleanText(post.description).length > 180 ? "..." : ""}
            </p>
            <div className="trending-hero-footer story-card-footer">
              <AuthorBlock post={post} onAuthorNavigate={onAuthorNavigate} />
              <MetaBar post={post} />
            </div>
          </div>
        </div>
      </div>
    </article>
  );
}

function MediumCard({ post, navigate, onAuthorNavigate }) {
  return (
    <article className="trending-small-card" onClick={() => navigate(`/post/${post.slug}/`)}>
      <div className="image-glass-wrapper trending-small-media">
        <img src={getMediaUrl(post.image) || DEFAULT_POST_IMAGE} alt={post.title} className="trending-small-image" loading="lazy" decoding="async" onError={(e) => withImageFallback(e, DEFAULT_POST_IMAGE)} />
      </div>
      <div className="trending-small-body">
        <div className="trending-small-top">
          <div className={`trending-small-badge ${getCategoryBadgeClass(post.category)}`}>{post.category?.title || "General"}</div>
        </div>
        <h3 className="trending-small-title">{post.title}</h3>
        <p className="trending-small-excerpt">
          {cleanText(post.description).slice(0, 110)}{cleanText(post.description).length > 110 ? "..." : ""}
        </p>
        <div className="story-card-footer story-card-footer--stacked">
          <AuthorBlock post={post} onAuthorNavigate={onAuthorNavigate} />
          <MetaBar post={post} className="story-meta-bar--between" />
        </div>
      </div>
    </article>
  );
}

function CompactCard({ post, navigate, onAuthorNavigate }) {
  return (
    <article className="story-grid-card" onClick={() => navigate(`/post/${post.slug}/`)}>
      <div className="image-glass-wrapper story-grid-media">
        <img src={getMediaUrl(post.image) || DEFAULT_POST_IMAGE} alt={post.title} className="story-grid-image" loading="lazy" decoding="async" onError={(e) => withImageFallback(e, DEFAULT_POST_IMAGE)} />
      </div>
      <div className="story-grid-body">
        <div className={`story-grid-category ${getCategoryBadgeClass(post.category)}`}>{post.category?.title || "General"}</div>
        <h4 className="story-grid-title">{post.title}</h4>
        <p className="story-grid-excerpt">
          {cleanText(post.description).slice(0, 90)}{cleanText(post.description).length > 90 ? "..." : ""}
        </p>
        <div className="story-card-footer story-card-footer--stacked">
          <AuthorBlock post={post} onAuthorNavigate={onAuthorNavigate} />
          <MetaBar post={post} className="story-meta-bar--between" />
        </div>
      </div>
    </article>
  );
}

function StorySection({
  posts = [],
  title = "Stories",
  showHeader = true,
  withContainer = true,
  maxPosts = null,
  cardsOnly = false,
  sectionClassName = "",
  variant = "editorial",
}) {
  const navigate = useNavigate();
  const displayPosts = typeof maxPosts === "number" ? posts.slice(0, maxPosts) : posts;
  const isTrending = variant === "trending";
  const isFullWidthEditorial = variant === "popular" || variant === "latest" || variant === "fullwidth";

  const handleAuthorNavigate = (e, profileId) => {
    e.stopPropagation();
    if (profileId) navigate(`/author/${profileId}/`);
  };

  const heroPost = cardsOnly ? null : displayPosts[0];
  const sidePosts = cardsOnly ? [] : displayPosts.slice(1, 3);
  const remainingPosts = cardsOnly ? displayPosts : displayPosts.slice(3);
  const fullWidthFeatured = displayPosts.slice(0, 2);
  const fullWidthCompact = displayPosts.slice(2, 6);

  return (
    <section className={`${withContainer ? "container mt-5" : "w-100 p-0 m-0"} ${sectionClassName}`.trim()}>
      {showHeader && (
        <div className="stories-section-header">
          <h2 className="stories-section-title">{title}</h2>
          <Link to="/stories" className="stories-section-link">{displayPosts.length} posts</Link>
        </div>
      )}

      {isFullWidthEditorial ? (
        <>
          <div className="row g-4">
            {fullWidthFeatured.map((post) => (
              <div key={post.id} className="col-lg-6">
                <FeaturedHorizontalCard post={post} navigate={navigate} onAuthorNavigate={handleAuthorNavigate} className="story-featured-card--fullwidth" />
              </div>
            ))}
          </div>
          {fullWidthCompact.length > 0 && (
            <div className="row g-4 mt-1">
              {fullWidthCompact.map((post) => (
                <div key={post.id} className="col-xl-3 col-md-6">
                  <CompactCard post={post} navigate={navigate} onAuthorNavigate={handleAuthorNavigate} />
                </div>
              ))}
            </div>
          )}
        </>
      ) : (
        <>
          <div className="row g-4">
            {heroPost && (
              <div className="col-12">
                <FeaturedHorizontalCard post={heroPost} navigate={navigate} onAuthorNavigate={handleAuthorNavigate} />
              </div>
            )}
            {sidePosts.map((post) => (
              <div key={post.id} className="col-lg-6">
                <MediumCard post={post} navigate={navigate} onAuthorNavigate={handleAuthorNavigate} />
              </div>
            ))}
          </div>

          {!isTrending && remainingPosts.length > 0 && (
            <div className="row g-4 mt-1">
              {remainingPosts.map((post) => (
                <div key={post.id} className="col-lg-4 col-md-6">
                  <CompactCard post={post} navigate={navigate} onAuthorNavigate={handleAuthorNavigate} />
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </section>
  );
}

export default StorySection;
