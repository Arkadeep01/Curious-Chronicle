import { Link, useNavigate } from "react-router-dom";
import moment from "moment";
import { getMediaUrl } from "../utils/media";

function StorySection({
  posts = [],
  title = "Stories",
  showHeader = true,
  withContainer = true,
  maxPosts = null,
  cardsOnly = false,
}) {
  const navigate = useNavigate();
  const displayPosts = typeof maxPosts === "number" ? posts.slice(0, maxPosts) : posts;

  const heroPost = cardsOnly ? null : displayPosts[0];
  const sidePosts = cardsOnly ? [] : displayPosts.slice(1, 3);
  const remainingPosts = cardsOnly ? displayPosts : displayPosts.slice(3);

  const cleanText = (html = "") => {
    return html
      .replace(/<[^>]*>/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  };

  const formatCardDate = (value) =>
    value ? moment(value).format("MMM D") : "--";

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

  const handleAuthorNavigate = (e, profileId) => {
    e.stopPropagation();

    if (profileId) {
      navigate(`/author/${profileId}/`);
    }
  };

  return (
    <section className={withContainer ? "container mt-5" : "w-100 p-0 m-0"}>
      {/* HEADER */}
      {showHeader && (
        <div className="stories-section-header">
          <h2 className="stories-section-title">{title}</h2>

          <Link to="/stories" className="stories-section-link">
            {displayPosts.length} posts
          </Link>
        </div>
      )}

      {/* HERO + SIDE */}
      <div className="row g-4">
        {/* HERO */}
        {heroPost && (
          <div className="col-12">
            <div
              className="trending-hero-card"
              onClick={() => navigate(`/post/${heroPost.slug}/`)}
            >
              <div className="row g-0 align-items-stretch">
                {/* IMAGE */}
                <div className="col-lg-6">
                  <div className="image-glass-wrapper">
                    <img
                      src={getMediaUrl(heroPost.image)}
                      alt={heroPost.title}
                      className="trending-hero-image"
                    />
                  </div>
                </div>

                {/* CONTENT */}
                <div className="col-lg-6">
                  <div className="trending-hero-body">
                    <div className={`trending-badge ${getCategoryBadgeClass(heroPost.category)}`}>
                      {heroPost.category?.title || "Featured"}
                    </div>

                    <h1 className="trending-hero-title">{heroPost.title}</h1>

                    <p className="trending-hero-description">
                      {cleanText(heroPost.description).slice(0, 180)}
                      ...
                    </p>

                    <div className="trending-hero-footer">
                      {/* AUTHOR */}
                      <div className="trending-author-wrapper">
                        <span
                          className="trending-author clickable-author"
                          onClick={(e) =>
                            handleAuthorNavigate(e, heroPost.profile?.id)
                          }
                        >
                          {heroPost.profile?.full_name ||
                            heroPost.user?.full_name ||
                            "Curious Chronicle Team"}
                        </span>

                        <div className="trending-author-bio">
                          Author
                          {heroPost.profile?.bio &&
                            ` | ${heroPost.profile.bio}`}
                        </div>
                      </div>

                      {/* META */}
                      <div className="trending-meta">
                        <span>👁 {heroPost.views ?? 0}</span>

                        <span>
                          {formatCardDate(heroPost.date)}
                        </span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* SIDE POSTS */}
        {sidePosts.map((post) => (
          <div key={post.id} className="col-lg-6">
            <div
              className="trending-small-card"
              onClick={() => navigate(`/post/${post.slug}/`)}
            >
              <div className="image-glass-wrapper">
                <img
                  src={getMediaUrl(post.image)}
                  alt={post.title}
                  className="trending-small-image"
                />
              </div>

                <div className="trending-small-body">
                <div className="trending-small-top">
                  <div className={`trending-small-badge ${getCategoryBadgeClass(post.category)}`}>
                    {post.category?.title || "Technology"}
                  </div>

                  <div className="trending-small-views">👁 {post.views ?? 0}</div>
                </div>

                <h3>{post.title}</h3>

                <p>
                  {cleanText(post.description).slice(0, 100)}
                  ...
                </p>

                <div className="trending-author-wrapper">
                  <span
                    className="trending-author clickable-author"
                    onClick={(e) => handleAuthorNavigate(e, post.profile?.id)}
                  >
                    {post.profile?.full_name || "Curious Chronicle Team"}
                  </span>

                  <div className="trending-author-bio">
                    Author
                    {post.profile?.bio && ` | ${post.profile.bio}`}
                  </div>
                </div>

                <div className="trending-meta mt-2">
                  <span>{formatCardDate(post.date)}</span>
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* GRID POSTS */}
      {remainingPosts.length > 0 && (
        <div className="row g-4 mt-2">
          {remainingPosts.map((post) => (
            <div key={post.id} className="col-lg-4 col-md-6">
              <div
                className="story-grid-card"
                onClick={() => navigate(`/post/${post.slug}/`)}
              >
                <div className="image-glass-wrapper">
                  <img
                    src={getMediaUrl(post.image)}
                    alt={post.title}
                    className="story-grid-image"
                  />
                </div>

                <div className="story-grid-body">
                  <div className={`story-grid-category ${getCategoryBadgeClass(post.category)}`}>
                    {post.category?.title || "Technology"}
                  </div>

                  <h4>{post.title}</h4>

                  <div className="trending-author-wrapper mt-2">
                    <span
                      className="trending-author clickable-author"
                      onClick={(e) => handleAuthorNavigate(e, post.profile?.id)}
                    >
                      {post.profile?.full_name || "Curious Chronicle Team"}
                    </span>

                    <div className="trending-author-bio">
                      Author
                      {post.profile?.bio && ` | ${post.profile.bio}`}
                    </div>
                  </div>

                  <p className="mt-3">
                    {cleanText(post.description).slice(0, 90)}
                    ...
                  </p>

                  <div className="story-grid-footer">
                    <span>👁 {post.views ?? 0}</span>

                    <span>{formatCardDate(post.date)}</span>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

export default StorySection;
