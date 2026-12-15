/* Global JS functions and symbols */

"use strict";

const DEFAULT_LENGTH_MENU = [[10, 25, 50, 100, -1], [10, 25, 50, 100, "All"]];
const DEFAULT_PAGE_LENGTH = 50;

/**
 * Format an ISK value for output.
 * @param {number} data Value to format
 * @param {string} magnitude Show value with given magnitude: "t", "b", "m", "k"
 * or "". Will be calculated when not specified.
 * @returns Formatted value or an empty string if there is no value
 */
function formatisk(data, magnitude = null) {
    if (data == null) return "";

    const powers = { t: 12, b: 9, m: 6, k: 3, "": 0 };
    if (!Object.hasOwn(powers, magnitude)) {
        if (data >= 10 ** 12) magnitude = "t";
        else if (data >= 10 ** 9) magnitude = "b";
        else if (data >= 10 ** 6) magnitude = "m";
        else if (data >= 10 ** 3) magnitude = "k";
        else magnitude = "";
    }

    return (
        (data / 10 ** powers[magnitude]).toLocaleString("en-US", {
            minimumFractionDigits: 1,
            maximumFractionDigits: 1,
        }) + magnitude
    );
}

/**
 * Convert a table value to a number for summing.
 * @param {*} value Number or string formatted with "," or "$"
 * @returns The number, or 0 for values that are neither number nor string
 */
function parseNumber(value) {
    if (typeof value === "number") return value;
    if (typeof value === "string") return value.replace(/[\$,]/g, "") * 1;
    return 0;
}

/**
 * Sum numbers in column and write result in footer row.
 * Includes all pages.
 * @param {object} api Api object of the datatable
 * @param {number} columnIdx Index number of columns to sum, starts with 0
 * @param {string} format Format of output, either "number" or "isk"
 * @param {string} search "applied" to sum only rows matching the table filter
 * or "none" to sum all rows
 */
function dataTableFooterSumColumn(
    api,
    columnIdx,
    format = "number",
    search = "applied"
) {
    const columnTotal = api
        .column(columnIdx, { search: search })
        .data()
        .reduce((sum, value) => sum + parseNumber(value), 0);

    const result =
        format === "isk"
            ? formatisk(columnTotal)
            : columnTotal.toLocaleString("en-US", { maximumFractionDigits: 0 });

    $(api.column(columnIdx).footer()).html(result);
}

/**
 * DataTables renderer for ISK values.
 * @param {string} magnitude See formatisk()
 * @returns Render function
 */
$.fn.dataTable.render.formatisk = function (magnitude = null) {
    return function (data, type) {
        // Search, order and type can use the original data
        return type === "display" ? formatisk(data, magnitude) : data;
    };
};

/**
 * Load the content of a modal when it is opened.
 *
 * The modal shows the page at its data-loader-url while loading.
 * The content comes from the data-ajax_url of the button that opened it.
 * @param {string} modalId Id of the modal
 * @param {string} modalContentId Id of the element receiving the content
 */
function handle_modal_events(modalId, modalContentId) {
    $("#" + modalId).on("show.bs.modal", function (event) {
        $(this).find(".modal-body").load($(this).data("loader-url"));

        const ajaxUrl = $(event.relatedTarget).data("ajax_url");
        $("#" + modalContentId).load(ajaxUrl, function (response, status, xhr) {
            if (status === "error") {
                $(this).find(".modal-body").html(`
                    <p class="text-danger">
                        Sorry but there was an error: ${xhr.status} ${xhr.statusText}
                    </p>`);
            }
        });
    });
}
