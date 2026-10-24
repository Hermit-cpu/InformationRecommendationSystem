import { mount } from "@vue/test-utils";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import AppDialog from "../src/components/AppDialog.vue";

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

afterEach(() => {
  document.body.innerHTML = "";
});

it("labels the dialog and exposes a close action", async () => {
  const wrapper = mount(AppDialog, {
    props: { open: true, title: "视频尚未支持" },
    slots: { default: "仅展示外部视频信息。" },
  });

  expect(wrapper.get('[role="dialog"]').attributes("aria-label")).toBe(
    "视频尚未支持",
  );
  await wrapper.get('[aria-label="关闭对话框"]').trigger("click");
  expect(wrapper.emitted("close")).toHaveLength(1);
});

it("closes on the native Escape cancellation event", async () => {
  const wrapper = mount(AppDialog, {
    props: { open: true, title: "个人功能" },
  });

  await wrapper.get("dialog").trigger("cancel");

  expect(wrapper.emitted("close")).toHaveLength(1);
});

it("prevents dismissal when the dialog is required", async () => {
  const wrapper = mount(AppDialog, {
    props: { open: true, title: "设置新密码", dismissible: false },
  });

  expect(wrapper.find('[aria-label="关闭对话框"]').exists()).toBe(false);
  await wrapper.get("dialog").trigger("cancel");
  expect(wrapper.emitted("close")).toBeUndefined();
});

it("synchronizes the native dialog with the open prop", async () => {
  const wrapper = mount(AppDialog, {
    props: { open: false, title: "个人功能" },
  });
  const dialog = wrapper.get("dialog").element as HTMLDialogElement;

  expect(dialog.open).toBe(false);
  await wrapper.setProps({ open: true });
  expect(dialog.open).toBe(true);
  await wrapper.setProps({ open: false });
  expect(dialog.open).toBe(false);
});

it("restores focus to the trigger after closing", async () => {
  const trigger = document.createElement("button");
  document.body.append(trigger);
  trigger.focus();

  const wrapper = mount(AppDialog, {
    attachTo: document.body,
    props: { open: false, title: "个人功能" },
  });
  await wrapper.setProps({ open: true });
  await wrapper.get('[aria-label="关闭对话框"]').trigger("click");
  await wrapper.setProps({ open: false });

  expect(document.activeElement).toBe(trigger);
  wrapper.unmount();
});
