/* Tests for moonmining/static/moonmining/js/global.js */

"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { describe, test } = require("node:test");
const vm = require("node:vm");

const GLOBAL_JS = path.join(__dirname, "../../static/moonmining/js/global.js");

/** Stand-in for an element and the jQuery object wrapping it. */
class FakeElement {
    constructor({ data = {}, children = {} } = {}) {
        this._data = data;
        this._children = children;
        this._handlers = {};
        this._loadCallback = null;
        this.content = null;
        this.loadedUrl = null;
    }

    data(key) {
        return this._data[key];
    }

    find(selector) {
        if (!(selector in this._children)) {
            throw new Error(`Unsupported selector: ${selector}`);
        }
        return this._children[selector];
    }

    html(content) {
        this.content = content;
    }

    on(eventName, handler) {
        this._handlers[eventName] = handler;
    }

    load(url, callback) {
        this.loadedUrl = url;
        this._loadCallback = callback;
    }

    /** Fire an event, like Bootstrap does when a button opens a modal. */
    trigger(eventName, event) {
        this._handlers[eventName].call(this, event);
    }

    /** Complete a started load(), like jQuery does on a response. */
    finishLoad(status, xhr) {
        this._loadCallback.call(this, "", status, xhr);
    }
}

/**
 * Stand-in for the api object of a datatable with a single column.
 * Only the filtered values match the current search of the table.
 */
class FakeTableApi {
    constructor(values, filteredValues = values) {
        this._values = values;
        this._filteredValues = filteredValues;
        this.footer = new FakeElement();
    }

    column(columnIdx, { search = "none" } = {}) {
        const values =
            search === "applied" ? this._filteredValues : this._values;
        return { data: () => values, footer: () => this.footer };
    }
}

/** Stand-in for jQuery, which finds the given elements by their id. */
function fakeJQuery(elements) {
    const $ = (target) => {
        if (typeof target !== "string") return target;
        const element = elements[target.slice(1)];
        if (!element) throw new Error(`Unknown element: ${target}`);
        return element;
    };
    $.fn = { dataTable: { render: {} } };
    return $;
}

/** Load global.js like a browser script. */
function loadGlobalJs(elements = {}) {
    const context = { $: fakeJQuery(elements) };
    vm.createContext(context);
    vm.runInContext(fs.readFileSync(GLOBAL_JS, "utf8"), context);
    return context;
}

describe("DEFAULT_LENGTH_MENU", () => {
    test("should have a matching page length for each label", () => {
        // given
        const ctx = loadGlobalJs();
        // when
        const menu = vm.runInContext("DEFAULT_LENGTH_MENU", ctx);
        // then
        const [lengths, labels] = JSON.parse(JSON.stringify(menu));
        assert.deepEqual(lengths, [10, 25, 50, 100, -1]); // -1 shows all rows
        assert.deepEqual(labels, [10, 25, 50, 100, "All"]);
    });
});

describe("formatisk", () => {
    const cases = [
        { name: "zero", args: [0], want: "0.0" },
        { name: "below one thousand", args: [999], want: "999.0" },
        { name: "thousands", args: [1_100], want: "1.1k" },
        { name: "start of thousands", args: [1_000], want: "1.0k" },
        { name: "start of millions", args: [10 ** 6], want: "1.0m" },
        { name: "start of billions", args: [10 ** 9], want: "1.0b" },
        { name: "start of trillions", args: [10 ** 12], want: "1.0t" },
        { name: "above trillions", args: [1.5 * 10 ** 15], want: "1,500.0t" },
        { name: "given magnitude", args: [1_100_000, "k"], want: "1,100.0k" },
        { name: "empty magnitude", args: [1_100_000, ""], want: "1,100,000.0" },
        { name: "unknown magnitude", args: [1_100_000, "x"], want: "1.1m" },
        { name: "null", args: [null], want: "" },
        { name: "undefined", args: [undefined], want: "" },
    ];
    for (const { name, args, want } of cases) {
        test(`should format ${name}`, () => {
            // given
            const ctx = loadGlobalJs();
            // when
            const result = ctx.formatisk(...args);
            // then
            assert.equal(result, want);
        });
    }
});

describe("parseNumber", () => {
    const cases = [
        { name: "number", value: 1.5, want: 1.5 },
        { name: "plain string", value: "12.5", want: 12.5 },
        { name: "formatted string", value: "$1,234,567", want: 1234567 },
        { name: "null", value: null, want: 0 },
        { name: "undefined", value: undefined, want: 0 },
    ];
    for (const { name, value, want } of cases) {
        test(`should parse ${name}`, () => {
            // given
            const ctx = loadGlobalJs();
            // when
            const result = ctx.parseNumber(value);
            // then
            assert.equal(result, want);
        });
    }
});

describe("dataTableFooterSumColumn", () => {
    test("should write sum without decimals by default", () => {
        // given
        const ctx = loadGlobalJs();
        const api = new FakeTableApi([1000.4, "2,000", null]);
        // when
        ctx.dataTableFooterSumColumn(api, 0);
        // then
        assert.equal(api.footer.content, "3,000");
    });

    test("should write sum as ISK", () => {
        // given
        const ctx = loadGlobalJs();
        const api = new FakeTableApi([1_000_000, 500_000]);
        // when
        ctx.dataTableFooterSumColumn(api, 0, "isk");
        // then
        assert.equal(api.footer.content, "1.5m");
    });

    test("should sum only rows matching the table filter", () => {
        // given
        const ctx = loadGlobalJs();
        const api = new FakeTableApi([100, 20, 3], [100, 3]);
        // when
        ctx.dataTableFooterSumColumn(api, 0);
        // then
        assert.equal(api.footer.content, "103");
    });

    test("should sum all rows when filter is ignored", () => {
        // given
        const ctx = loadGlobalJs();
        const api = new FakeTableApi([100, 20, 3], [100, 3]);
        // when
        ctx.dataTableFooterSumColumn(api, 0, "number", "none");
        // then
        assert.equal(api.footer.content, "123");
    });

    test("should write zero when table is empty", () => {
        // given
        const ctx = loadGlobalJs();
        const api = new FakeTableApi([]);
        // when
        ctx.dataTableFooterSumColumn(api, 0);
        // then
        assert.equal(api.footer.content, "0");
    });
});

describe("formatisk renderer", () => {
    test("should format value for display", () => {
        // given
        const ctx = loadGlobalJs();
        const render = ctx.$.fn.dataTable.render.formatisk();
        // when
        const result = render(1_500_000, "display");
        // then
        assert.equal(result, "1.5m");
    });

    test("should format value for display with given magnitude", () => {
        // given
        const ctx = loadGlobalJs();
        const render = ctx.$.fn.dataTable.render.formatisk("k");
        // when
        const result = render(1_500_000, "display");
        // then
        assert.equal(result, "1,500.0k");
    });

    test("should return original value for sorting", () => {
        // given
        const ctx = loadGlobalJs();
        const render = ctx.$.fn.dataTable.render.formatisk();
        // when
        const result = render(1_500_000, "sort");
        // then
        assert.equal(result, 1_500_000);
    });
});

describe("handle_modal_events", () => {
    /** Create a modal with events set up and the button that opens it. */
    function setUpModal() {
        const modalBody = new FakeElement();
        const contentBody = new FakeElement();
        const modal = new FakeElement({
            data: { "loader-url": "/loader" },
            children: { ".modal-body": modalBody },
        });
        const content = new FakeElement({
            children: { ".modal-body": contentBody },
        });
        const button = new FakeElement({ data: { ajax_url: "/moon/1" } });
        const ctx = loadGlobalJs({ myModal: modal, myModalContent: content });
        ctx.handle_modal_events("myModal", "myModalContent");
        return { modal, modalBody, content, contentBody, button };
    }

    test("should load spinner and content when modal opens", () => {
        // given
        const { modal, modalBody, content, button } = setUpModal();
        // when
        modal.trigger("show.bs.modal", { relatedTarget: button });
        // then
        assert.equal(modalBody.loadedUrl, "/loader");
        assert.equal(content.loadedUrl, "/moon/1");
    });

    test("should show error when content can not be loaded", () => {
        // given
        const { modal, content, contentBody, button } = setUpModal();
        modal.trigger("show.bs.modal", { relatedTarget: button });
        // when
        content.finishLoad("error", { status: 404, statusText: "Not Found" });
        // then
        assert.match(contentBody.content, /404 Not Found/);
    });

    test("should not show error when content was loaded", () => {
        // given
        const { modal, content, contentBody, button } = setUpModal();
        modal.trigger("show.bs.modal", { relatedTarget: button });
        // when
        content.finishLoad("success", { status: 200, statusText: "OK" });
        // then
        assert.equal(contentBody.content, null);
    });
});
