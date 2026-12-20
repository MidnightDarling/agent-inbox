// What a page was asked when it was opened: the words after `#` in its address, and any after `?`.
//
// The panel's window says them after `#`. On Windows the window is handed its address through .NET,
// which takes what follows a `?` in the address of a file for part of the file's name, and then finds
// no such file. A page opened by hand in a browser may still be asked after `?`. Where both speak of
// the same thing, what follows `#` is heard.

const words = (text) => [...new URLSearchParams(text.slice(1))];

/**
 * @param {{ hash: string, search: string }} place The address, as `location` gives it.
 * @returns {URLSearchParams}
 */
export const asked = (place = location) => new URLSearchParams([...words(place.hash), ...words(place.search)]);
