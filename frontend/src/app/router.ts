import { createRouter, createWebHistory } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { useReaderStore } from "../stores/reader";
import AdminLayout from "./AdminLayout.vue";
import ReaderLayout from "./ReaderLayout.vue";
import AdminAccountsPage from "../pages/admin/AdminAccountsPage.vue";
import AdminArticlesPage from "../pages/admin/AdminArticlesPage.vue";
import AdminDatasetsPage from "../pages/admin/AdminDatasetsPage.vue";
import AdminExperimentsPage from "../pages/admin/AdminExperimentsPage.vue";
import AdminJobsPage from "../pages/admin/AdminJobsPage.vue";
import AdminOverviewPage from "../pages/admin/AdminOverviewPage.vue";
import AdminQualityPage from "../pages/admin/AdminQualityPage.vue";
import AdminResultsPage from "../pages/admin/AdminResultsPage.vue";
import AdminSourcesPage from "../pages/admin/AdminSourcesPage.vue";
import AdminStrategyPage from "../pages/admin/AdminStrategyPage.vue";
import AdminWorldPage from "../pages/admin/AdminWorldPage.vue";
import ArticlePage from "../pages/reader/ArticlePage.vue";
import ChangePasswordPage from "../pages/reader/ChangePasswordPage.vue";
import DiscoverPage from "../pages/reader/DiscoverPage.vue";
import FavoritesPage from "../pages/reader/FavoritesPage.vue";
import FeedbackPage from "../pages/reader/FeedbackPage.vue";
import ForbiddenPage from "../pages/reader/ForbiddenPage.vue";
import HistoryPage from "../pages/reader/HistoryPage.vue";
import HomePage from "../pages/reader/HomePage.vue";
import InterestsPage from "../pages/reader/InterestsPage.vue";
import LoginPage from "../pages/reader/LoginPage.vue";
import MePage from "../pages/reader/MePage.vue";
import ModelConfigPage from "../pages/reader/ModelConfigPage.vue";
import NotesPage from "../pages/reader/NotesPage.vue";
import NotFoundPage from "../pages/reader/NotFoundPage.vue";

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior(to, from, savedPosition) {
    if (to.path === from.path) return false;
    if (
      to.name === "home" ||
      to.name === "discover" ||
      to.name === "favorites" ||
      to.name === "notes" ||
      to.name === "history"
    ) {
      const reader = useReaderStore();
      const top =
        to.name === "home"
          ? reader.homeScrollPosition(to.fullPath)
          : to.name === "discover"
            ? reader.catalogScrollPosition(to.fullPath)
            : reader.libraryScrollPosition(to.fullPath);
      return { ...(savedPosition ?? { left: 0, top }), behavior: "instant" };
    }
    return savedPosition ?? { top: 0 };
  },
  routes: [
    {
      path: "/login",
      name: "login",
      component: LoginPage,
      meta: { public: true },
    },
    {
      path: "/",
      component: ReaderLayout,
      children: [
        { path: "", name: "home", component: HomePage },
        { path: "discover", name: "discover", component: DiscoverPage },
        {
          path: "articles/:articleId",
          name: "article",
          component: ArticlePage,
        },
        { path: "favorites", name: "favorites", component: FavoritesPage },
        { path: "notes", name: "notes", component: NotesPage },
        { path: "me", name: "me", component: MePage },
        { path: "me/history", name: "history", component: HistoryPage },
        {
          path: "settings/interests",
          name: "interests",
          component: InterestsPage,
        },
        {
          path: "settings/feedback",
          name: "feedback",
          component: FeedbackPage,
        },
        {
          path: "settings/model",
          name: "model",
          component: ModelConfigPage,
        },
        {
          path: "settings/password",
          name: "password",
          component: ChangePasswordPage,
        },
        {
          path: "forbidden",
          name: "forbidden",
          component: ForbiddenPage,
        },
        {
          path: ":pathMatch(.*)*",
          name: "not-found",
          component: NotFoundPage,
        },
      ],
    },
    {
      path: "/admin",
      component: AdminLayout,
      meta: { admin: true },
      children: [
        {
          path: "",
          name: "admin-overview",
          component: AdminOverviewPage,
        },
        {
          path: "sources",
          name: "admin-sources",
          component: AdminSourcesPage,
        },
        {
          path: "articles",
          name: "admin-articles",
          component: AdminArticlesPage,
        },
        {
          path: "data-quality",
          name: "admin-quality",
          component: AdminQualityPage,
        },
        {
          path: "recommendation",
          name: "admin-strategy",
          component: AdminStrategyPage,
        },
        { path: "world", name: "admin-world", component: AdminWorldPage },
        {
          path: "datasets",
          name: "admin-datasets",
          component: AdminDatasetsPage,
        },
        {
          path: "experiments",
          name: "admin-experiments",
          component: AdminExperimentsPage,
        },
        {
          path: "experiment-results",
          name: "admin-results",
          component: AdminResultsPage,
        },
        { path: "jobs", name: "admin-jobs", component: AdminJobsPage },
        {
          path: "accounts",
          name: "admin-accounts",
          component: AdminAccountsPage,
        },
        {
          path: ":pathMatch(.*)*",
          name: "admin-not-found",
          component: NotFoundPage,
        },
      ],
    },
  ],
});

router.beforeEach(async (to) => {
  const auth = useAuthStore();
  await auth.initialize();

  if (to.meta.public) return true;
  if (!auth.authenticated) {
    return { name: "login", query: { returnTo: to.fullPath } };
  }
  if (auth.mustChangePassword && to.name !== "password") {
    return { name: "password" };
  }
  if (to.matched.some((record) => record.meta.admin) && !auth.isAdmin) {
    return { name: "forbidden" };
  }
  return true;
});

export default router;
