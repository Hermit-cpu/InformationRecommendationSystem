import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, expect, it, vi } from "vitest";
import { createPinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import SiteHeader from "../src/components/SiteHeader.vue";

const routeComponent = { template: "<main />" };

beforeEach(() => {
  HTMLDialogElement.prototype.showModal = vi.fn(function (
    this: HTMLDialogElement,
  ) {
    this.open = true;
  });
  HTMLDialogElement.prototype.close = vi.fn(function (this: HTMLDialogElement) {
    this.open = false;
    this.dispatchEvent(new Event("close"));
  });
});

async function mountHeader(initialRoute: string) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", name: "home", component: routeComponent },
      { path: "/discover", name: "discover", component: routeComponent },
      { path: "/favorites", name: "favorites", component: routeComponent },
      { path: "/notes", name: "notes", component: routeComponent },
      { path: "/me", name: "me", component: routeComponent },
    ],
  });
  await router.push(initialRoute);
  await router.isReady();

  const push = vi.spyOn(router, "push");
  const replace = vi.spyOn(router, "replace");
  const wrapper = mount(SiteHeader, {
    global: { plugins: [createPinia(), router] },
  });

  return { push, replace, router, wrapper };
}

async function submitSearch(
  wrapper: Awaited<ReturnType<typeof mountHeader>>["wrapper"],
  query: string,
) {
  await wrapper.get("#site-search-input").setValue(query);
  await wrapper.get('form[role="search"]').trigger("submit");
  await flushPromises();
}

it.each(["", "   \t"])(
  "ignores blank search submissions (%j)",
  async (query) => {
    const { push, replace, router, wrapper } = await mountHeader("/");

    await submitSearch(wrapper, query);

    expect(router.currentRoute.value.fullPath).toBe("/");
    expect(push).not.toHaveBeenCalled();
    expect(replace).not.toHaveBeenCalled();
  },
);

it("trims a nonempty search and pushes discover from home", async () => {
  const { push, replace, router, wrapper } = await mountHeader("/");

  await submitSearch(wrapper, "  orbital science  ");

  expect(router.currentRoute.value.path).toBe("/discover");
  expect(router.currentRoute.value.query).toEqual({ q: "orbital science" });
  expect(push).toHaveBeenCalledTimes(1);
  expect(replace).not.toHaveBeenCalled();
});

it("replaces the current discover route for another search", async () => {
  const { push, replace, router, wrapper } = await mountHeader(
    "/discover?q=initial",
  );

  await submitSearch(wrapper, "  lunar science  ");

  expect(router.currentRoute.value.path).toBe("/discover");
  expect(router.currentRoute.value.query).toEqual({ q: "lunar science" });
  expect(replace).toHaveBeenCalledTimes(1);
  expect(push).not.toHaveBeenCalled();
});
