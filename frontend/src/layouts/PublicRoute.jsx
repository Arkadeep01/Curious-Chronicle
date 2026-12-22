// Public routes remain accessible; MainWrapper waits for the session restore
// attempt before rendering the app.
const PublicRoute = ({ children }) => children;

export default PublicRoute;
