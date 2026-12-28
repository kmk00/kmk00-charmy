"use strict";
var __create = Object.create;
var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __getProtoOf = Object.getPrototypeOf;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __commonJS = (cb, mod) => function __require() {
  try {
    return mod || (0, cb[__getOwnPropNames(cb)[0]])((mod = { exports: {} }).exports, mod), mod.exports;
  } catch (e) {
    throw mod = 0, e;
  }
};
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toESM = (mod, isNodeMode, target) => (target = mod != null ? __create(__getProtoOf(mod)) : {}, __copyProps(
  // If the importer is in node compatibility mode or this is not an ESM
  // file that has been converted to a CommonJS file using a Babel-
  // compatible transform (i.e. "__esModule" has not been set), then set
  // "default" to the CommonJS "module.exports" for node compatibility.
  isNodeMode || !mod || !mod.__esModule ? __defProp(target, "default", { value: mod, enumerable: true }) : target,
  mod
));

// node_modules/ws/lib/constants.js
var require_constants = __commonJS({
  "node_modules/ws/lib/constants.js"(exports2, module2) {
    "use strict";
    var BINARY_TYPES = ["nodebuffer", "arraybuffer", "fragments"];
    var hasBlob = typeof Blob !== "undefined";
    if (hasBlob) BINARY_TYPES.push("blob");
    module2.exports = {
      BINARY_TYPES,
      EMPTY_BUFFER: Buffer.alloc(0),
      GUID: "258EAFA5-E914-47DA-95CA-C5AB0DC85B11",
      hasBlob,
      kForOnEventAttribute: /* @__PURE__ */ Symbol("kIsForOnEventAttribute"),
      kListener: /* @__PURE__ */ Symbol("kListener"),
      kStatusCode: /* @__PURE__ */ Symbol("status-code"),
      kWebSocket: /* @__PURE__ */ Symbol("websocket"),
      NOOP: () => {
      }
    };
  }
});

// node_modules/ws/lib/buffer-util.js
var require_buffer_util = __commonJS({
  "node_modules/ws/lib/buffer-util.js"(exports2, module2) {
    "use strict";
    var { EMPTY_BUFFER } = require_constants();
    var FastBuffer = Buffer[Symbol.species];
    function concat(list, totalLength) {
      if (list.length === 0) return EMPTY_BUFFER;
      if (list.length === 1) return list[0];
      const target = Buffer.allocUnsafe(totalLength);
      let offset = 0;
      for (let i = 0; i < list.length; i++) {
        const buf = list[i];
        target.set(buf, offset);
        offset += buf.length;
      }
      if (offset < totalLength) {
        return new FastBuffer(target.buffer, target.byteOffset, offset);
      }
      return target;
    }
    function _mask(source, mask, output, offset, length) {
      for (let i = 0; i < length; i++) {
        output[offset + i] = source[i] ^ mask[i & 3];
      }
    }
    function _unmask(buffer, mask) {
      for (let i = 0; i < buffer.length; i++) {
        buffer[i] ^= mask[i & 3];
      }
    }
    function toArrayBuffer(buf) {
      if (buf.length === buf.buffer.byteLength) {
        return buf.buffer;
      }
      return buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.length);
    }
    function toBuffer(data) {
      toBuffer.readOnly = true;
      if (Buffer.isBuffer(data)) return data;
      let buf;
      if (data instanceof ArrayBuffer) {
        buf = new FastBuffer(data);
      } else if (ArrayBuffer.isView(data)) {
        buf = new FastBuffer(data.buffer, data.byteOffset, data.byteLength);
      } else {
        buf = Buffer.from(data);
        toBuffer.readOnly = false;
      }
      return buf;
    }
    module2.exports = {
      concat,
      mask: _mask,
      toArrayBuffer,
      toBuffer,
      unmask: _unmask
    };
    if (!process.env.WS_NO_BUFFER_UTIL) {
      try {
        const bufferUtil = require("bufferutil");
        module2.exports.mask = function(source, mask, output, offset, length) {
          if (length < 48) _mask(source, mask, output, offset, length);
          else bufferUtil.mask(source, mask, output, offset, length);
        };
        module2.exports.unmask = function(buffer, mask) {
          if (buffer.length < 32) _unmask(buffer, mask);
          else bufferUtil.unmask(buffer, mask);
        };
      } catch (e) {
      }
    }
  }
});

// node_modules/ws/lib/limiter.js
var require_limiter = __commonJS({
  "node_modules/ws/lib/limiter.js"(exports2, module2) {
    "use strict";
    var kDone = /* @__PURE__ */ Symbol("kDone");
    var kRun = /* @__PURE__ */ Symbol("kRun");
    var Limiter = class {
      /**
       * Creates a new `Limiter`.
       *
       * @param {Number} [concurrency=Infinity] The maximum number of jobs allowed
       *     to run concurrently
       */
      constructor(concurrency) {
        this[kDone] = () => {
          this.pending--;
          this[kRun]();
        };
        this.concurrency = concurrency || Infinity;
        this.jobs = [];
        this.pending = 0;
      }
      /**
       * Adds a job to the queue.
       *
       * @param {Function} job The job to run
       * @public
       */
      add(job) {
        this.jobs.push(job);
        this[kRun]();
      }
      /**
       * Removes a job from the queue and runs it if possible.
       *
       * @private
       */
      [kRun]() {
        if (this.pending === this.concurrency) return;
        if (this.jobs.length) {
          const job = this.jobs.shift();
          this.pending++;
          job(this[kDone]);
        }
      }
    };
    module2.exports = Limiter;
  }
});

// node_modules/ws/lib/permessage-deflate.js
var require_permessage_deflate = __commonJS({
  "node_modules/ws/lib/permessage-deflate.js"(exports2, module2) {
    "use strict";
    var zlib = require("zlib");
    var bufferUtil = require_buffer_util();
    var Limiter = require_limiter();
    var { kStatusCode } = require_constants();
    var FastBuffer = Buffer[Symbol.species];
    var TRAILER = Buffer.from([0, 0, 255, 255]);
    var kPerMessageDeflate = /* @__PURE__ */ Symbol("permessage-deflate");
    var kTotalLength = /* @__PURE__ */ Symbol("total-length");
    var kCallback = /* @__PURE__ */ Symbol("callback");
    var kBuffers = /* @__PURE__ */ Symbol("buffers");
    var kError = /* @__PURE__ */ Symbol("error");
    var zlibLimiter;
    var PerMessageDeflate = class {
      /**
       * Creates a PerMessageDeflate instance.
       *
       * @param {Object} [options] Configuration options
       * @param {(Boolean|Number)} [options.clientMaxWindowBits] Advertise support
       *     for, or request, a custom client window size
       * @param {Boolean} [options.clientNoContextTakeover=false] Advertise/
       *     acknowledge disabling of client context takeover
       * @param {Number} [options.concurrencyLimit=10] The number of concurrent
       *     calls to zlib
       * @param {(Boolean|Number)} [options.serverMaxWindowBits] Request/confirm the
       *     use of a custom server window size
       * @param {Boolean} [options.serverNoContextTakeover=false] Request/accept
       *     disabling of server context takeover
       * @param {Number} [options.threshold=1024] Size (in bytes) below which
       *     messages should not be compressed if context takeover is disabled
       * @param {Object} [options.zlibDeflateOptions] Options to pass to zlib on
       *     deflate
       * @param {Object} [options.zlibInflateOptions] Options to pass to zlib on
       *     inflate
       * @param {Boolean} [isServer=false] Create the instance in either server or
       *     client mode
       * @param {Number} [maxPayload=0] The maximum allowed message length
       */
      constructor(options, isServer, maxPayload) {
        this._maxPayload = maxPayload | 0;
        this._options = options || {};
        this._threshold = this._options.threshold !== void 0 ? this._options.threshold : 1024;
        this._isServer = !!isServer;
        this._deflate = null;
        this._inflate = null;
        this.params = null;
        if (!zlibLimiter) {
          const concurrency = this._options.concurrencyLimit !== void 0 ? this._options.concurrencyLimit : 10;
          zlibLimiter = new Limiter(concurrency);
        }
      }
      /**
       * @type {String}
       */
      static get extensionName() {
        return "permessage-deflate";
      }
      /**
       * Create an extension negotiation offer.
       *
       * @return {Object} Extension parameters
       * @public
       */
      offer() {
        const params = {};
        if (this._options.serverNoContextTakeover) {
          params.server_no_context_takeover = true;
        }
        if (this._options.clientNoContextTakeover) {
          params.client_no_context_takeover = true;
        }
        if (this._options.serverMaxWindowBits) {
          params.server_max_window_bits = this._options.serverMaxWindowBits;
        }
        if (this._options.clientMaxWindowBits) {
          params.client_max_window_bits = this._options.clientMaxWindowBits;
        } else if (this._options.clientMaxWindowBits == null) {
          params.client_max_window_bits = true;
        }
        return params;
      }
      /**
       * Accept an extension negotiation offer/response.
       *
       * @param {Array} configurations The extension negotiation offers/reponse
       * @return {Object} Accepted configuration
       * @public
       */
      accept(configurations) {
        configurations = this.normalizeParams(configurations);
        this.params = this._isServer ? this.acceptAsServer(configurations) : this.acceptAsClient(configurations);
        return this.params;
      }
      /**
       * Releases all resources used by the extension.
       *
       * @public
       */
      cleanup() {
        if (this._inflate) {
          this._inflate.close();
          this._inflate = null;
        }
        if (this._deflate) {
          const callback = this._deflate[kCallback];
          this._deflate.close();
          this._deflate = null;
          if (callback) {
            callback(
              new Error(
                "The deflate stream was closed while data was being processed"
              )
            );
          }
        }
      }
      /**
       *  Accept an extension negotiation offer.
       *
       * @param {Array} offers The extension negotiation offers
       * @return {Object} Accepted configuration
       * @private
       */
      acceptAsServer(offers) {
        const opts = this._options;
        const accepted = offers.find((params) => {
          if (opts.serverNoContextTakeover === false && params.server_no_context_takeover || params.server_max_window_bits && (opts.serverMaxWindowBits === false || typeof opts.serverMaxWindowBits === "number" && opts.serverMaxWindowBits > params.server_max_window_bits) || typeof opts.clientMaxWindowBits === "number" && !params.client_max_window_bits) {
            return false;
          }
          return true;
        });
        if (!accepted) {
          throw new Error("None of the extension offers can be accepted");
        }
        if (opts.serverNoContextTakeover) {
          accepted.server_no_context_takeover = true;
        }
        if (opts.clientNoContextTakeover) {
          accepted.client_no_context_takeover = true;
        }
        if (typeof opts.serverMaxWindowBits === "number") {
          accepted.server_max_window_bits = opts.serverMaxWindowBits;
        }
        if (typeof opts.clientMaxWindowBits === "number") {
          accepted.client_max_window_bits = opts.clientMaxWindowBits;
        } else if (accepted.client_max_window_bits === true || opts.clientMaxWindowBits === false) {
          delete accepted.client_max_window_bits;
        }
        return accepted;
      }
      /**
       * Accept the extension negotiation response.
       *
       * @param {Array} response The extension negotiation response
       * @return {Object} Accepted configuration
       * @private
       */
      acceptAsClient(response) {
        const params = response[0];
        if (this._options.clientNoContextTakeover === false && params.client_no_context_takeover) {
          throw new Error('Unexpected parameter "client_no_context_takeover"');
        }
        if (!params.client_max_window_bits) {
          if (typeof this._options.clientMaxWindowBits === "number") {
            params.client_max_window_bits = this._options.clientMaxWindowBits;
          }
        } else if (this._options.clientMaxWindowBits === false || typeof this._options.clientMaxWindowBits === "number" && params.client_max_window_bits > this._options.clientMaxWindowBits) {
          throw new Error(
            'Unexpected or invalid parameter "client_max_window_bits"'
          );
        }
        return params;
      }
      /**
       * Normalize parameters.
       *
       * @param {Array} configurations The extension negotiation offers/reponse
       * @return {Array} The offers/response with normalized parameters
       * @private
       */
      normalizeParams(configurations) {
        configurations.forEach((params) => {
          Object.keys(params).forEach((key) => {
            let value = params[key];
            if (value.length > 1) {
              throw new Error(`Parameter "${key}" must have only a single value`);
            }
            value = value[0];
            if (key === "client_max_window_bits") {
              if (value !== true) {
                const num = +value;
                if (!Number.isInteger(num) || num < 8 || num > 15) {
                  throw new TypeError(
                    `Invalid value for parameter "${key}": ${value}`
                  );
                }
                value = num;
              } else if (!this._isServer) {
                throw new TypeError(
                  `Invalid value for parameter "${key}": ${value}`
                );
              }
            } else if (key === "server_max_window_bits") {
              const num = +value;
              if (!Number.isInteger(num) || num < 8 || num > 15) {
                throw new TypeError(
                  `Invalid value for parameter "${key}": ${value}`
                );
              }
              value = num;
            } else if (key === "client_no_context_takeover" || key === "server_no_context_takeover") {
              if (value !== true) {
                throw new TypeError(
                  `Invalid value for parameter "${key}": ${value}`
                );
              }
            } else {
              throw new Error(`Unknown parameter "${key}"`);
            }
            params[key] = value;
          });
        });
        return configurations;
      }
      /**
       * Decompress data. Concurrency limited.
       *
       * @param {Buffer} data Compressed data
       * @param {Boolean} fin Specifies whether or not this is the last fragment
       * @param {Function} callback Callback
       * @public
       */
      decompress(data, fin, callback) {
        zlibLimiter.add((done) => {
          this._decompress(data, fin, (err, result) => {
            done();
            callback(err, result);
          });
        });
      }
      /**
       * Compress data. Concurrency limited.
       *
       * @param {(Buffer|String)} data Data to compress
       * @param {Boolean} fin Specifies whether or not this is the last fragment
       * @param {Function} callback Callback
       * @public
       */
      compress(data, fin, callback) {
        zlibLimiter.add((done) => {
          this._compress(data, fin, (err, result) => {
            done();
            callback(err, result);
          });
        });
      }
      /**
       * Decompress data.
       *
       * @param {Buffer} data Compressed data
       * @param {Boolean} fin Specifies whether or not this is the last fragment
       * @param {Function} callback Callback
       * @private
       */
      _decompress(data, fin, callback) {
        const endpoint = this._isServer ? "client" : "server";
        if (!this._inflate) {
          const key = `${endpoint}_max_window_bits`;
          const windowBits = typeof this.params[key] !== "number" ? zlib.Z_DEFAULT_WINDOWBITS : this.params[key];
          this._inflate = zlib.createInflateRaw({
            ...this._options.zlibInflateOptions,
            windowBits
          });
          this._inflate[kPerMessageDeflate] = this;
          this._inflate[kTotalLength] = 0;
          this._inflate[kBuffers] = [];
          this._inflate.on("error", inflateOnError);
          this._inflate.on("data", inflateOnData);
        }
        this._inflate[kCallback] = callback;
        this._inflate.write(data);
        if (fin) this._inflate.write(TRAILER);
        this._inflate.flush(() => {
          const err = this._inflate[kError];
          if (err) {
            this._inflate.close();
            this._inflate = null;
            callback(err);
            return;
          }
          const data2 = bufferUtil.concat(
            this._inflate[kBuffers],
            this._inflate[kTotalLength]
          );
          if (this._inflate._readableState.endEmitted) {
            this._inflate.close();
            this._inflate = null;
          } else {
            this._inflate[kTotalLength] = 0;
            this._inflate[kBuffers] = [];
            if (fin && this.params[`${endpoint}_no_context_takeover`]) {
              this._inflate.reset();
            }
          }
          callback(null, data2);
        });
      }
      /**
       * Compress data.
       *
       * @param {(Buffer|String)} data Data to compress
       * @param {Boolean} fin Specifies whether or not this is the last fragment
       * @param {Function} callback Callback
       * @private
       */
      _compress(data, fin, callback) {
        const endpoint = this._isServer ? "server" : "client";
        if (!this._deflate) {
          const key = `${endpoint}_max_window_bits`;
          const windowBits = typeof this.params[key] !== "number" ? zlib.Z_DEFAULT_WINDOWBITS : this.params[key];
          this._deflate = zlib.createDeflateRaw({
            ...this._options.zlibDeflateOptions,
            windowBits
          });
          this._deflate[kTotalLength] = 0;
          this._deflate[kBuffers] = [];
          this._deflate.on("data", deflateOnData);
        }
        this._deflate[kCallback] = callback;
        this._deflate.write(data);
        this._deflate.flush(zlib.Z_SYNC_FLUSH, () => {
          if (!this._deflate) {
            return;
          }
          let data2 = bufferUtil.concat(
            this._deflate[kBuffers],
            this._deflate[kTotalLength]
          );
          if (fin) {
            data2 = new FastBuffer(data2.buffer, data2.byteOffset, data2.length - 4);
          }
          this._deflate[kCallback] = null;
          this._deflate[kTotalLength] = 0;
          this._deflate[kBuffers] = [];
          if (fin && this.params[`${endpoint}_no_context_takeover`]) {
            this._deflate.reset();
          }
          callback(null, data2);
        });
      }
    };
    module2.exports = PerMessageDeflate;
    function deflateOnData(chunk) {
      this[kBuffers].push(chunk);
      this[kTotalLength] += chunk.length;
    }
    function inflateOnData(chunk) {
      this[kTotalLength] += chunk.length;
      if (this[kPerMessageDeflate]._maxPayload < 1 || this[kTotalLength] <= this[kPerMessageDeflate]._maxPayload) {
        this[kBuffers].push(chunk);
        return;
      }
      this[kError] = new RangeError("Max payload size exceeded");
      this[kError].code = "WS_ERR_UNSUPPORTED_MESSAGE_LENGTH";
      this[kError][kStatusCode] = 1009;
      this.removeListener("data", inflateOnData);
      this.reset();
    }
    function inflateOnError(err) {
      this[kPerMessageDeflate]._inflate = null;
      if (this[kError]) {
        this[kCallback](this[kError]);
        return;
      }
      err[kStatusCode] = 1007;
      this[kCallback](err);
    }
  }
});

// node_modules/ws/lib/validation.js
var require_validation = __commonJS({
  "node_modules/ws/lib/validation.js"(exports2, module2) {
    "use strict";
    var { isUtf8 } = require("buffer");
    var { hasBlob } = require_constants();
    var tokenChars = [
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      // 0 - 15
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      // 16 - 31
      0,
      1,
      0,
      1,
      1,
      1,
      1,
      1,
      0,
      0,
      1,
      1,
      0,
      1,
      1,
      0,
      // 32 - 47
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      0,
      0,
      0,
      0,
      0,
      0,
      // 48 - 63
      0,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      // 64 - 79
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      0,
      0,
      0,
      1,
      1,
      // 80 - 95
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      // 96 - 111
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      0,
      1,
      0,
      1,
      0
      // 112 - 127
    ];
    function isValidStatusCode(code) {
      return code >= 1e3 && code <= 1014 && code !== 1004 && code !== 1005 && code !== 1006 || code >= 3e3 && code <= 4999;
    }
    function _isValidUTF8(buf) {
      const len = buf.length;
      let i = 0;
      while (i < len) {
        if ((buf[i] & 128) === 0) {
          i++;
        } else if ((buf[i] & 224) === 192) {
          if (i + 1 === len || (buf[i + 1] & 192) !== 128 || (buf[i] & 254) === 192) {
            return false;
          }
          i += 2;
        } else if ((buf[i] & 240) === 224) {
          if (i + 2 >= len || (buf[i + 1] & 192) !== 128 || (buf[i + 2] & 192) !== 128 || buf[i] === 224 && (buf[i + 1] & 224) === 128 || // Overlong
          buf[i] === 237 && (buf[i + 1] & 224) === 160) {
            return false;
          }
          i += 3;
        } else if ((buf[i] & 248) === 240) {
          if (i + 3 >= len || (buf[i + 1] & 192) !== 128 || (buf[i + 2] & 192) !== 128 || (buf[i + 3] & 192) !== 128 || buf[i] === 240 && (buf[i + 1] & 240) === 128 || // Overlong
          buf[i] === 244 && buf[i + 1] > 143 || buf[i] > 244) {
            return false;
          }
          i += 4;
        } else {
          return false;
        }
      }
      return true;
    }
    function isBlob(value) {
      return hasBlob && typeof value === "object" && typeof value.arrayBuffer === "function" && typeof value.type === "string" && typeof value.stream === "function" && (value[Symbol.toStringTag] === "Blob" || value[Symbol.toStringTag] === "File");
    }
    module2.exports = {
      isBlob,
      isValidStatusCode,
      isValidUTF8: _isValidUTF8,
      tokenChars
    };
    if (isUtf8) {
      module2.exports.isValidUTF8 = function(buf) {
        return buf.length < 24 ? _isValidUTF8(buf) : isUtf8(buf);
      };
    } else if (!process.env.WS_NO_UTF_8_VALIDATE) {
      try {
        const isValidUTF8 = require("utf-8-validate");
        module2.exports.isValidUTF8 = function(buf) {
          return buf.length < 32 ? _isValidUTF8(buf) : isValidUTF8(buf);
        };
      } catch (e) {
      }
    }
  }
});

// node_modules/ws/lib/receiver.js
var require_receiver = __commonJS({
  "node_modules/ws/lib/receiver.js"(exports2, module2) {
    "use strict";
    var { Writable } = require("stream");
    var PerMessageDeflate = require_permessage_deflate();
    var {
      BINARY_TYPES,
      EMPTY_BUFFER,
      kStatusCode,
      kWebSocket
    } = require_constants();
    var { concat, toArrayBuffer, unmask } = require_buffer_util();
    var { isValidStatusCode, isValidUTF8 } = require_validation();
    var FastBuffer = Buffer[Symbol.species];
    var GET_INFO = 0;
    var GET_PAYLOAD_LENGTH_16 = 1;
    var GET_PAYLOAD_LENGTH_64 = 2;
    var GET_MASK = 3;
    var GET_DATA = 4;
    var INFLATING = 5;
    var DEFER_EVENT = 6;
    var Receiver2 = class extends Writable {
      /**
       * Creates a Receiver instance.
       *
       * @param {Object} [options] Options object
       * @param {Boolean} [options.allowSynchronousEvents=true] Specifies whether
       *     any of the `'message'`, `'ping'`, and `'pong'` events can be emitted
       *     multiple times in the same tick
       * @param {String} [options.binaryType=nodebuffer] The type for binary data
       * @param {Object} [options.extensions] An object containing the negotiated
       *     extensions
       * @param {Boolean} [options.isServer=false] Specifies whether to operate in
       *     client or server mode
       * @param {Number} [options.maxPayload=0] The maximum allowed message length
       * @param {Boolean} [options.skipUTF8Validation=false] Specifies whether or
       *     not to skip UTF-8 validation for text and close messages
       */
      constructor(options = {}) {
        super();
        this._allowSynchronousEvents = options.allowSynchronousEvents !== void 0 ? options.allowSynchronousEvents : true;
        this._binaryType = options.binaryType || BINARY_TYPES[0];
        this._extensions = options.extensions || {};
        this._isServer = !!options.isServer;
        this._maxPayload = options.maxPayload | 0;
        this._skipUTF8Validation = !!options.skipUTF8Validation;
        this[kWebSocket] = void 0;
        this._bufferedBytes = 0;
        this._buffers = [];
        this._compressed = false;
        this._payloadLength = 0;
        this._mask = void 0;
        this._fragmented = 0;
        this._masked = false;
        this._fin = false;
        this._opcode = 0;
        this._totalPayloadLength = 0;
        this._messageLength = 0;
        this._fragments = [];
        this._errored = false;
        this._loop = false;
        this._state = GET_INFO;
      }
      /**
       * Implements `Writable.prototype._write()`.
       *
       * @param {Buffer} chunk The chunk of data to write
       * @param {String} encoding The character encoding of `chunk`
       * @param {Function} cb Callback
       * @private
       */
      _write(chunk, encoding, cb) {
        if (this._opcode === 8 && this._state == GET_INFO) return cb();
        this._bufferedBytes += chunk.length;
        this._buffers.push(chunk);
        this.startLoop(cb);
      }
      /**
       * Consumes `n` bytes from the buffered data.
       *
       * @param {Number} n The number of bytes to consume
       * @return {Buffer} The consumed bytes
       * @private
       */
      consume(n) {
        this._bufferedBytes -= n;
        if (n === this._buffers[0].length) return this._buffers.shift();
        if (n < this._buffers[0].length) {
          const buf = this._buffers[0];
          this._buffers[0] = new FastBuffer(
            buf.buffer,
            buf.byteOffset + n,
            buf.length - n
          );
          return new FastBuffer(buf.buffer, buf.byteOffset, n);
        }
        const dst = Buffer.allocUnsafe(n);
        do {
          const buf = this._buffers[0];
          const offset = dst.length - n;
          if (n >= buf.length) {
            dst.set(this._buffers.shift(), offset);
          } else {
            dst.set(new Uint8Array(buf.buffer, buf.byteOffset, n), offset);
            this._buffers[0] = new FastBuffer(
              buf.buffer,
              buf.byteOffset + n,
              buf.length - n
            );
          }
          n -= buf.length;
        } while (n > 0);
        return dst;
      }
      /**
       * Starts the parsing loop.
       *
       * @param {Function} cb Callback
       * @private
       */
      startLoop(cb) {
        this._loop = true;
        do {
          switch (this._state) {
            case GET_INFO:
              this.getInfo(cb);
              break;
            case GET_PAYLOAD_LENGTH_16:
              this.getPayloadLength16(cb);
              break;
            case GET_PAYLOAD_LENGTH_64:
              this.getPayloadLength64(cb);
              break;
            case GET_MASK:
              this.getMask();
              break;
            case GET_DATA:
              this.getData(cb);
              break;
            case INFLATING:
            case DEFER_EVENT:
              this._loop = false;
              return;
          }
        } while (this._loop);
        if (!this._errored) cb();
      }
      /**
       * Reads the first two bytes of a frame.
       *
       * @param {Function} cb Callback
       * @private
       */
      getInfo(cb) {
        if (this._bufferedBytes < 2) {
          this._loop = false;
          return;
        }
        const buf = this.consume(2);
        if ((buf[0] & 48) !== 0) {
          const error = this.createError(
            RangeError,
            "RSV2 and RSV3 must be clear",
            true,
            1002,
            "WS_ERR_UNEXPECTED_RSV_2_3"
          );
          cb(error);
          return;
        }
        const compressed = (buf[0] & 64) === 64;
        if (compressed && !this._extensions[PerMessageDeflate.extensionName]) {
          const error = this.createError(
            RangeError,
            "RSV1 must be clear",
            true,
            1002,
            "WS_ERR_UNEXPECTED_RSV_1"
          );
          cb(error);
          return;
        }
        this._fin = (buf[0] & 128) === 128;
        this._opcode = buf[0] & 15;
        this._payloadLength = buf[1] & 127;
        if (this._opcode === 0) {
          if (compressed) {
            const error = this.createError(
              RangeError,
              "RSV1 must be clear",
              true,
              1002,
              "WS_ERR_UNEXPECTED_RSV_1"
            );
            cb(error);
            return;
          }
          if (!this._fragmented) {
            const error = this.createError(
              RangeError,
              "invalid opcode 0",
              true,
              1002,
              "WS_ERR_INVALID_OPCODE"
            );
            cb(error);
            return;
          }
          this._opcode = this._fragmented;
        } else if (this._opcode === 1 || this._opcode === 2) {
          if (this._fragmented) {
            const error = this.createError(
              RangeError,
              `invalid opcode ${this._opcode}`,
              true,
              1002,
              "WS_ERR_INVALID_OPCODE"
            );
            cb(error);
            return;
          }
          this._compressed = compressed;
        } else if (this._opcode > 7 && this._opcode < 11) {
          if (!this._fin) {
            const error = this.createError(
              RangeError,
              "FIN must be set",
              true,
              1002,
              "WS_ERR_EXPECTED_FIN"
            );
            cb(error);
            return;
          }
          if (compressed) {
            const error = this.createError(
              RangeError,
              "RSV1 must be clear",
              true,
              1002,
              "WS_ERR_UNEXPECTED_RSV_1"
            );
            cb(error);
            return;
          }
          if (this._payloadLength > 125 || this._opcode === 8 && this._payloadLength === 1) {
            const error = this.createError(
              RangeError,
              `invalid payload length ${this._payloadLength}`,
              true,
              1002,
              "WS_ERR_INVALID_CONTROL_PAYLOAD_LENGTH"
            );
            cb(error);
            return;
          }
        } else {
          const error = this.createError(
            RangeError,
            `invalid opcode ${this._opcode}`,
            true,
            1002,
            "WS_ERR_INVALID_OPCODE"
          );
          cb(error);
          return;
        }
        if (!this._fin && !this._fragmented) this._fragmented = this._opcode;
        this._masked = (buf[1] & 128) === 128;
        if (this._isServer) {
          if (!this._masked) {
            const error = this.createError(
              RangeError,
              "MASK must be set",
              true,
              1002,
              "WS_ERR_EXPECTED_MASK"
            );
            cb(error);
            return;
          }
        } else if (this._masked) {
          const error = this.createError(
            RangeError,
            "MASK must be clear",
            true,
            1002,
            "WS_ERR_UNEXPECTED_MASK"
          );
          cb(error);
          return;
        }
        if (this._payloadLength === 126) this._state = GET_PAYLOAD_LENGTH_16;
        else if (this._payloadLength === 127) this._state = GET_PAYLOAD_LENGTH_64;
        else this.haveLength(cb);
      }
      /**
       * Gets extended payload length (7+16).
       *
       * @param {Function} cb Callback
       * @private
       */
      getPayloadLength16(cb) {
        if (this._bufferedBytes < 2) {
          this._loop = false;
          return;
        }
        this._payloadLength = this.consume(2).readUInt16BE(0);
        this.haveLength(cb);
      }
      /**
       * Gets extended payload length (7+64).
       *
       * @param {Function} cb Callback
       * @private
       */
      getPayloadLength64(cb) {
        if (this._bufferedBytes < 8) {
          this._loop = false;
          return;
        }
        const buf = this.consume(8);
        const num = buf.readUInt32BE(0);
        if (num > Math.pow(2, 53 - 32) - 1) {
          const error = this.createError(
            RangeError,
            "Unsupported WebSocket frame: payload length > 2^53 - 1",
            false,
            1009,
            "WS_ERR_UNSUPPORTED_DATA_PAYLOAD_LENGTH"
          );
          cb(error);
          return;
        }
        this._payloadLength = num * Math.pow(2, 32) + buf.readUInt32BE(4);
        this.haveLength(cb);
      }
      /**
       * Payload length has been read.
       *
       * @param {Function} cb Callback
       * @private
       */
      haveLength(cb) {
        if (this._payloadLength && this._opcode < 8) {
          this._totalPayloadLength += this._payloadLength;
          if (this._totalPayloadLength > this._maxPayload && this._maxPayload > 0) {
            const error = this.createError(
              RangeError,
              "Max payload size exceeded",
              false,
              1009,
              "WS_ERR_UNSUPPORTED_MESSAGE_LENGTH"
            );
            cb(error);
            return;
          }
        }
        if (this._masked) this._state = GET_MASK;
        else this._state = GET_DATA;
      }
      /**
       * Reads mask bytes.
       *
       * @private
       */
      getMask() {
        if (this._bufferedBytes < 4) {
          this._loop = false;
          return;
        }
        this._mask = this.consume(4);
        this._state = GET_DATA;
      }
      /**
       * Reads data bytes.
       *
       * @param {Function} cb Callback
       * @private
       */
      getData(cb) {
        let data = EMPTY_BUFFER;
        if (this._payloadLength) {
          if (this._bufferedBytes < this._payloadLength) {
            this._loop = false;
            return;
          }
          data = this.consume(this._payloadLength);
          if (this._masked && (this._mask[0] | this._mask[1] | this._mask[2] | this._mask[3]) !== 0) {
            unmask(data, this._mask);
          }
        }
        if (this._opcode > 7) {
          this.controlMessage(data, cb);
          return;
        }
        if (this._compressed) {
          this._state = INFLATING;
          this.decompress(data, cb);
          return;
        }
        if (data.length) {
          this._messageLength = this._totalPayloadLength;
          this._fragments.push(data);
        }
        this.dataMessage(cb);
      }
      /**
       * Decompresses data.
       *
       * @param {Buffer} data Compressed data
       * @param {Function} cb Callback
       * @private
       */
      decompress(data, cb) {
        const perMessageDeflate = this._extensions[PerMessageDeflate.extensionName];
        perMessageDeflate.decompress(data, this._fin, (err, buf) => {
          if (err) return cb(err);
          if (buf.length) {
            this._messageLength += buf.length;
            if (this._messageLength > this._maxPayload && this._maxPayload > 0) {
              const error = this.createError(
                RangeError,
                "Max payload size exceeded",
                false,
                1009,
                "WS_ERR_UNSUPPORTED_MESSAGE_LENGTH"
              );
              cb(error);
              return;
            }
            this._fragments.push(buf);
          }
          this.dataMessage(cb);
          if (this._state === GET_INFO) this.startLoop(cb);
        });
      }
      /**
       * Handles a data message.
       *
       * @param {Function} cb Callback
       * @private
       */
      dataMessage(cb) {
        if (!this._fin) {
          this._state = GET_INFO;
          return;
        }
        const messageLength = this._messageLength;
        const fragments = this._fragments;
        this._totalPayloadLength = 0;
        this._messageLength = 0;
        this._fragmented = 0;
        this._fragments = [];
        if (this._opcode === 2) {
          let data;
          if (this._binaryType === "nodebuffer") {
            data = concat(fragments, messageLength);
          } else if (this._binaryType === "arraybuffer") {
            data = toArrayBuffer(concat(fragments, messageLength));
          } else if (this._binaryType === "blob") {
            data = new Blob(fragments);
          } else {
            data = fragments;
          }
          if (this._allowSynchronousEvents) {
            this.emit("message", data, true);
            this._state = GET_INFO;
          } else {
            this._state = DEFER_EVENT;
            setImmediate(() => {
              this.emit("message", data, true);
              this._state = GET_INFO;
              this.startLoop(cb);
            });
          }
        } else {
          const buf = concat(fragments, messageLength);
          if (!this._skipUTF8Validation && !isValidUTF8(buf)) {
            const error = this.createError(
              Error,
              "invalid UTF-8 sequence",
              true,
              1007,
              "WS_ERR_INVALID_UTF8"
            );
            cb(error);
            return;
          }
          if (this._state === INFLATING || this._allowSynchronousEvents) {
            this.emit("message", buf, false);
            this._state = GET_INFO;
          } else {
            this._state = DEFER_EVENT;
            setImmediate(() => {
              this.emit("message", buf, false);
              this._state = GET_INFO;
              this.startLoop(cb);
            });
          }
        }
      }
      /**
       * Handles a control message.
       *
       * @param {Buffer} data Data to handle
       * @return {(Error|RangeError|undefined)} A possible error
       * @private
       */
      controlMessage(data, cb) {
        if (this._opcode === 8) {
          if (data.length === 0) {
            this._loop = false;
            this.emit("conclude", 1005, EMPTY_BUFFER);
            this.end();
          } else {
            const code = data.readUInt16BE(0);
            if (!isValidStatusCode(code)) {
              const error = this.createError(
                RangeError,
                `invalid status code ${code}`,
                true,
                1002,
                "WS_ERR_INVALID_CLOSE_CODE"
              );
              cb(error);
              return;
            }
            const buf = new FastBuffer(
              data.buffer,
              data.byteOffset + 2,
              data.length - 2
            );
            if (!this._skipUTF8Validation && !isValidUTF8(buf)) {
              const error = this.createError(
                Error,
                "invalid UTF-8 sequence",
                true,
                1007,
                "WS_ERR_INVALID_UTF8"
              );
              cb(error);
              return;
            }
            this._loop = false;
            this.emit("conclude", code, buf);
            this.end();
          }
          this._state = GET_INFO;
          return;
        }
        if (this._allowSynchronousEvents) {
          this.emit(this._opcode === 9 ? "ping" : "pong", data);
          this._state = GET_INFO;
        } else {
          this._state = DEFER_EVENT;
          setImmediate(() => {
            this.emit(this._opcode === 9 ? "ping" : "pong", data);
            this._state = GET_INFO;
            this.startLoop(cb);
          });
        }
      }
      /**
       * Builds an error object.
       *
       * @param {function(new:Error|RangeError)} ErrorCtor The error constructor
       * @param {String} message The error message
       * @param {Boolean} prefix Specifies whether or not to add a default prefix to
       *     `message`
       * @param {Number} statusCode The status code
       * @param {String} errorCode The exposed error code
       * @return {(Error|RangeError)} The error
       * @private
       */
      createError(ErrorCtor, message, prefix, statusCode, errorCode) {
        this._loop = false;
        this._errored = true;
        const err = new ErrorCtor(
          prefix ? `Invalid WebSocket frame: ${message}` : message
        );
        Error.captureStackTrace(err, this.createError);
        err.code = errorCode;
        err[kStatusCode] = statusCode;
        return err;
      }
    };
    module2.exports = Receiver2;
  }
});

// node_modules/ws/lib/sender.js
var require_sender = __commonJS({
  "node_modules/ws/lib/sender.js"(exports2, module2) {
    "use strict";
    var { Duplex } = require("stream");
    var { randomFillSync } = require("crypto");
    var PerMessageDeflate = require_permessage_deflate();
    var { EMPTY_BUFFER, kWebSocket, NOOP } = require_constants();
    var { isBlob, isValidStatusCode } = require_validation();
    var { mask: applyMask, toBuffer } = require_buffer_util();
    var kByteLength = /* @__PURE__ */ Symbol("kByteLength");
    var maskBuffer = Buffer.alloc(4);
    var RANDOM_POOL_SIZE = 8 * 1024;
    var randomPool;
    var randomPoolPointer = RANDOM_POOL_SIZE;
    var DEFAULT = 0;
    var DEFLATING = 1;
    var GET_BLOB_DATA = 2;
    var Sender2 = class _Sender {
      /**
       * Creates a Sender instance.
       *
       * @param {Duplex} socket The connection socket
       * @param {Object} [extensions] An object containing the negotiated extensions
       * @param {Function} [generateMask] The function used to generate the masking
       *     key
       */
      constructor(socket, extensions, generateMask) {
        this._extensions = extensions || {};
        if (generateMask) {
          this._generateMask = generateMask;
          this._maskBuffer = Buffer.alloc(4);
        }
        this._socket = socket;
        this._firstFragment = true;
        this._compress = false;
        this._bufferedBytes = 0;
        this._queue = [];
        this._state = DEFAULT;
        this.onerror = NOOP;
        this[kWebSocket] = void 0;
      }
      /**
       * Frames a piece of data according to the HyBi WebSocket protocol.
       *
       * @param {(Buffer|String)} data The data to frame
       * @param {Object} options Options object
       * @param {Boolean} [options.fin=false] Specifies whether or not to set the
       *     FIN bit
       * @param {Function} [options.generateMask] The function used to generate the
       *     masking key
       * @param {Boolean} [options.mask=false] Specifies whether or not to mask
       *     `data`
       * @param {Buffer} [options.maskBuffer] The buffer used to store the masking
       *     key
       * @param {Number} options.opcode The opcode
       * @param {Boolean} [options.readOnly=false] Specifies whether `data` can be
       *     modified
       * @param {Boolean} [options.rsv1=false] Specifies whether or not to set the
       *     RSV1 bit
       * @return {(Buffer|String)[]} The framed data
       * @public
       */
      static frame(data, options) {
        let mask;
        let merge = false;
        let offset = 2;
        let skipMasking = false;
        if (options.mask) {
          mask = options.maskBuffer || maskBuffer;
          if (options.generateMask) {
            options.generateMask(mask);
          } else {
            if (randomPoolPointer === RANDOM_POOL_SIZE) {
              if (randomPool === void 0) {
                randomPool = Buffer.alloc(RANDOM_POOL_SIZE);
              }
              randomFillSync(randomPool, 0, RANDOM_POOL_SIZE);
              randomPoolPointer = 0;
            }
            mask[0] = randomPool[randomPoolPointer++];
            mask[1] = randomPool[randomPoolPointer++];
            mask[2] = randomPool[randomPoolPointer++];
            mask[3] = randomPool[randomPoolPointer++];
          }
          skipMasking = (mask[0] | mask[1] | mask[2] | mask[3]) === 0;
          offset = 6;
        }
        let dataLength;
        if (typeof data === "string") {
          if ((!options.mask || skipMasking) && options[kByteLength] !== void 0) {
            dataLength = options[kByteLength];
          } else {
            data = Buffer.from(data);
            dataLength = data.length;
          }
        } else {
          dataLength = data.length;
          merge = options.mask && options.readOnly && !skipMasking;
        }
        let payloadLength = dataLength;
        if (dataLength >= 65536) {
          offset += 8;
          payloadLength = 127;
        } else if (dataLength > 125) {
          offset += 2;
          payloadLength = 126;
        }
        const target = Buffer.allocUnsafe(merge ? dataLength + offset : offset);
        target[0] = options.fin ? options.opcode | 128 : options.opcode;
        if (options.rsv1) target[0] |= 64;
        target[1] = payloadLength;
        if (payloadLength === 126) {
          target.writeUInt16BE(dataLength, 2);
        } else if (payloadLength === 127) {
          target[2] = target[3] = 0;
          target.writeUIntBE(dataLength, 4, 6);
        }
        if (!options.mask) return [target, data];
        target[1] |= 128;
        target[offset - 4] = mask[0];
        target[offset - 3] = mask[1];
        target[offset - 2] = mask[2];
        target[offset - 1] = mask[3];
        if (skipMasking) return [target, data];
        if (merge) {
          applyMask(data, mask, target, offset, dataLength);
          return [target];
        }
        applyMask(data, mask, data, 0, dataLength);
        return [target, data];
      }
      /**
       * Sends a close message to the other peer.
       *
       * @param {Number} [code] The status code component of the body
       * @param {(String|Buffer)} [data] The message component of the body
       * @param {Boolean} [mask=false] Specifies whether or not to mask the message
       * @param {Function} [cb] Callback
       * @public
       */
      close(code, data, mask, cb) {
        let buf;
        if (code === void 0) {
          buf = EMPTY_BUFFER;
        } else if (typeof code !== "number" || !isValidStatusCode(code)) {
          throw new TypeError("First argument must be a valid error code number");
        } else if (data === void 0 || !data.length) {
          buf = Buffer.allocUnsafe(2);
          buf.writeUInt16BE(code, 0);
        } else {
          const length = Buffer.byteLength(data);
          if (length > 123) {
            throw new RangeError("The message must not be greater than 123 bytes");
          }
          buf = Buffer.allocUnsafe(2 + length);
          buf.writeUInt16BE(code, 0);
          if (typeof data === "string") {
            buf.write(data, 2);
          } else {
            buf.set(data, 2);
          }
        }
        const options = {
          [kByteLength]: buf.length,
          fin: true,
          generateMask: this._generateMask,
          mask,
          maskBuffer: this._maskBuffer,
          opcode: 8,
          readOnly: false,
          rsv1: false
        };
        if (this._state !== DEFAULT) {
          this.enqueue([this.dispatch, buf, false, options, cb]);
        } else {
          this.sendFrame(_Sender.frame(buf, options), cb);
        }
      }
      /**
       * Sends a ping message to the other peer.
       *
       * @param {*} data The message to send
       * @param {Boolean} [mask=false] Specifies whether or not to mask `data`
       * @param {Function} [cb] Callback
       * @public
       */
      ping(data, mask, cb) {
        let byteLength;
        let readOnly;
        if (typeof data === "string") {
          byteLength = Buffer.byteLength(data);
          readOnly = false;
        } else if (isBlob(data)) {
          byteLength = data.size;
          readOnly = false;
        } else {
          data = toBuffer(data);
          byteLength = data.length;
          readOnly = toBuffer.readOnly;
        }
        if (byteLength > 125) {
          throw new RangeError("The data size must not be greater than 125 bytes");
        }
        const options = {
          [kByteLength]: byteLength,
          fin: true,
          generateMask: this._generateMask,
          mask,
          maskBuffer: this._maskBuffer,
          opcode: 9,
          readOnly,
          rsv1: false
        };
        if (isBlob(data)) {
          if (this._state !== DEFAULT) {
            this.enqueue([this.getBlobData, data, false, options, cb]);
          } else {
            this.getBlobData(data, false, options, cb);
          }
        } else if (this._state !== DEFAULT) {
          this.enqueue([this.dispatch, data, false, options, cb]);
        } else {
          this.sendFrame(_Sender.frame(data, options), cb);
        }
      }
      /**
       * Sends a pong message to the other peer.
       *
       * @param {*} data The message to send
       * @param {Boolean} [mask=false] Specifies whether or not to mask `data`
       * @param {Function} [cb] Callback
       * @public
       */
      pong(data, mask, cb) {
        let byteLength;
        let readOnly;
        if (typeof data === "string") {
          byteLength = Buffer.byteLength(data);
          readOnly = false;
        } else if (isBlob(data)) {
          byteLength = data.size;
          readOnly = false;
        } else {
          data = toBuffer(data);
          byteLength = data.length;
          readOnly = toBuffer.readOnly;
        }
        if (byteLength > 125) {
          throw new RangeError("The data size must not be greater than 125 bytes");
        }
        const options = {
          [kByteLength]: byteLength,
          fin: true,
          generateMask: this._generateMask,
          mask,
          maskBuffer: this._maskBuffer,
          opcode: 10,
          readOnly,
          rsv1: false
        };
        if (isBlob(data)) {
          if (this._state !== DEFAULT) {
            this.enqueue([this.getBlobData, data, false, options, cb]);
          } else {
            this.getBlobData(data, false, options, cb);
          }
        } else if (this._state !== DEFAULT) {
          this.enqueue([this.dispatch, data, false, options, cb]);
        } else {
          this.sendFrame(_Sender.frame(data, options), cb);
        }
      }
      /**
       * Sends a data message to the other peer.
       *
       * @param {*} data The message to send
       * @param {Object} options Options object
       * @param {Boolean} [options.binary=false] Specifies whether `data` is binary
       *     or text
       * @param {Boolean} [options.compress=false] Specifies whether or not to
       *     compress `data`
       * @param {Boolean} [options.fin=false] Specifies whether the fragment is the
       *     last one
       * @param {Boolean} [options.mask=false] Specifies whether or not to mask
       *     `data`
       * @param {Function} [cb] Callback
       * @public
       */
      send(data, options, cb) {
        const perMessageDeflate = this._extensions[PerMessageDeflate.extensionName];
        let opcode = options.binary ? 2 : 1;
        let rsv1 = options.compress;
        let byteLength;
        let readOnly;
        if (typeof data === "string") {
          byteLength = Buffer.byteLength(data);
          readOnly = false;
        } else if (isBlob(data)) {
          byteLength = data.size;
          readOnly = false;
        } else {
          data = toBuffer(data);
          byteLength = data.length;
          readOnly = toBuffer.readOnly;
        }
        if (this._firstFragment) {
          this._firstFragment = false;
          if (rsv1 && perMessageDeflate && perMessageDeflate.params[perMessageDeflate._isServer ? "server_no_context_takeover" : "client_no_context_takeover"]) {
            rsv1 = byteLength >= perMessageDeflate._threshold;
          }
          this._compress = rsv1;
        } else {
          rsv1 = false;
          opcode = 0;
        }
        if (options.fin) this._firstFragment = true;
        const opts = {
          [kByteLength]: byteLength,
          fin: options.fin,
          generateMask: this._generateMask,
          mask: options.mask,
          maskBuffer: this._maskBuffer,
          opcode,
          readOnly,
          rsv1
        };
        if (isBlob(data)) {
          if (this._state !== DEFAULT) {
            this.enqueue([this.getBlobData, data, this._compress, opts, cb]);
          } else {
            this.getBlobData(data, this._compress, opts, cb);
          }
        } else if (this._state !== DEFAULT) {
          this.enqueue([this.dispatch, data, this._compress, opts, cb]);
        } else {
          this.dispatch(data, this._compress, opts, cb);
        }
      }
      /**
       * Gets the contents of a blob as binary data.
       *
       * @param {Blob} blob The blob
       * @param {Boolean} [compress=false] Specifies whether or not to compress
       *     the data
       * @param {Object} options Options object
       * @param {Boolean} [options.fin=false] Specifies whether or not to set the
       *     FIN bit
       * @param {Function} [options.generateMask] The function used to generate the
       *     masking key
       * @param {Boolean} [options.mask=false] Specifies whether or not to mask
       *     `data`
       * @param {Buffer} [options.maskBuffer] The buffer used to store the masking
       *     key
       * @param {Number} options.opcode The opcode
       * @param {Boolean} [options.readOnly=false] Specifies whether `data` can be
       *     modified
       * @param {Boolean} [options.rsv1=false] Specifies whether or not to set the
       *     RSV1 bit
       * @param {Function} [cb] Callback
       * @private
       */
      getBlobData(blob, compress, options, cb) {
        this._bufferedBytes += options[kByteLength];
        this._state = GET_BLOB_DATA;
        blob.arrayBuffer().then((arrayBuffer) => {
          if (this._socket.destroyed) {
            const err = new Error(
              "The socket was closed while the blob was being read"
            );
            process.nextTick(callCallbacks, this, err, cb);
            return;
          }
          this._bufferedBytes -= options[kByteLength];
          const data = toBuffer(arrayBuffer);
          if (!compress) {
            this._state = DEFAULT;
            this.sendFrame(_Sender.frame(data, options), cb);
            this.dequeue();
          } else {
            this.dispatch(data, compress, options, cb);
          }
        }).catch((err) => {
          process.nextTick(onError, this, err, cb);
        });
      }
      /**
       * Dispatches a message.
       *
       * @param {(Buffer|String)} data The message to send
       * @param {Boolean} [compress=false] Specifies whether or not to compress
       *     `data`
       * @param {Object} options Options object
       * @param {Boolean} [options.fin=false] Specifies whether or not to set the
       *     FIN bit
       * @param {Function} [options.generateMask] The function used to generate the
       *     masking key
       * @param {Boolean} [options.mask=false] Specifies whether or not to mask
       *     `data`
       * @param {Buffer} [options.maskBuffer] The buffer used to store the masking
       *     key
       * @param {Number} options.opcode The opcode
       * @param {Boolean} [options.readOnly=false] Specifies whether `data` can be
       *     modified
       * @param {Boolean} [options.rsv1=false] Specifies whether or not to set the
       *     RSV1 bit
       * @param {Function} [cb] Callback
       * @private
       */
      dispatch(data, compress, options, cb) {
        if (!compress) {
          this.sendFrame(_Sender.frame(data, options), cb);
          return;
        }
        const perMessageDeflate = this._extensions[PerMessageDeflate.extensionName];
        this._bufferedBytes += options[kByteLength];
        this._state = DEFLATING;
        perMessageDeflate.compress(data, options.fin, (_, buf) => {
          if (this._socket.destroyed) {
            const err = new Error(
              "The socket was closed while data was being compressed"
            );
            callCallbacks(this, err, cb);
            return;
          }
          this._bufferedBytes -= options[kByteLength];
          this._state = DEFAULT;
          options.readOnly = false;
          this.sendFrame(_Sender.frame(buf, options), cb);
          this.dequeue();
        });
      }
      /**
       * Executes queued send operations.
       *
       * @private
       */
      dequeue() {
        while (this._state === DEFAULT && this._queue.length) {
          const params = this._queue.shift();
          this._bufferedBytes -= params[3][kByteLength];
          Reflect.apply(params[0], this, params.slice(1));
        }
      }
      /**
       * Enqueues a send operation.
       *
       * @param {Array} params Send operation parameters.
       * @private
       */
      enqueue(params) {
        this._bufferedBytes += params[3][kByteLength];
        this._queue.push(params);
      }
      /**
       * Sends a frame.
       *
       * @param {(Buffer | String)[]} list The frame to send
       * @param {Function} [cb] Callback
       * @private
       */
      sendFrame(list, cb) {
        if (list.length === 2) {
          this._socket.cork();
          this._socket.write(list[0]);
          this._socket.write(list[1], cb);
          this._socket.uncork();
        } else {
          this._socket.write(list[0], cb);
        }
      }
    };
    module2.exports = Sender2;
    function callCallbacks(sender, err, cb) {
      if (typeof cb === "function") cb(err);
      for (let i = 0; i < sender._queue.length; i++) {
        const params = sender._queue[i];
        const callback = params[params.length - 1];
        if (typeof callback === "function") callback(err);
      }
    }
    function onError(sender, err, cb) {
      callCallbacks(sender, err, cb);
      sender.onerror(err);
    }
  }
});

// node_modules/ws/lib/event-target.js
var require_event_target = __commonJS({
  "node_modules/ws/lib/event-target.js"(exports2, module2) {
    "use strict";
    var { kForOnEventAttribute, kListener } = require_constants();
    var kCode = /* @__PURE__ */ Symbol("kCode");
    var kData = /* @__PURE__ */ Symbol("kData");
    var kError = /* @__PURE__ */ Symbol("kError");
    var kMessage = /* @__PURE__ */ Symbol("kMessage");
    var kReason = /* @__PURE__ */ Symbol("kReason");
    var kTarget = /* @__PURE__ */ Symbol("kTarget");
    var kType = /* @__PURE__ */ Symbol("kType");
    var kWasClean = /* @__PURE__ */ Symbol("kWasClean");
    var Event = class {
      /**
       * Create a new `Event`.
       *
       * @param {String} type The name of the event
       * @throws {TypeError} If the `type` argument is not specified
       */
      constructor(type) {
        this[kTarget] = null;
        this[kType] = type;
      }
      /**
       * @type {*}
       */
      get target() {
        return this[kTarget];
      }
      /**
       * @type {String}
       */
      get type() {
        return this[kType];
      }
    };
    Object.defineProperty(Event.prototype, "target", { enumerable: true });
    Object.defineProperty(Event.prototype, "type", { enumerable: true });
    var CloseEvent = class extends Event {
      /**
       * Create a new `CloseEvent`.
       *
       * @param {String} type The name of the event
       * @param {Object} [options] A dictionary object that allows for setting
       *     attributes via object members of the same name
       * @param {Number} [options.code=0] The status code explaining why the
       *     connection was closed
       * @param {String} [options.reason=''] A human-readable string explaining why
       *     the connection was closed
       * @param {Boolean} [options.wasClean=false] Indicates whether or not the
       *     connection was cleanly closed
       */
      constructor(type, options = {}) {
        super(type);
        this[kCode] = options.code === void 0 ? 0 : options.code;
        this[kReason] = options.reason === void 0 ? "" : options.reason;
        this[kWasClean] = options.wasClean === void 0 ? false : options.wasClean;
      }
      /**
       * @type {Number}
       */
      get code() {
        return this[kCode];
      }
      /**
       * @type {String}
       */
      get reason() {
        return this[kReason];
      }
      /**
       * @type {Boolean}
       */
      get wasClean() {
        return this[kWasClean];
      }
    };
    Object.defineProperty(CloseEvent.prototype, "code", { enumerable: true });
    Object.defineProperty(CloseEvent.prototype, "reason", { enumerable: true });
    Object.defineProperty(CloseEvent.prototype, "wasClean", { enumerable: true });
    var ErrorEvent = class extends Event {
      /**
       * Create a new `ErrorEvent`.
       *
       * @param {String} type The name of the event
       * @param {Object} [options] A dictionary object that allows for setting
       *     attributes via object members of the same name
       * @param {*} [options.error=null] The error that generated this event
       * @param {String} [options.message=''] The error message
       */
      constructor(type, options = {}) {
        super(type);
        this[kError] = options.error === void 0 ? null : options.error;
        this[kMessage] = options.message === void 0 ? "" : options.message;
      }
      /**
       * @type {*}
       */
      get error() {
        return this[kError];
      }
      /**
       * @type {String}
       */
      get message() {
        return this[kMessage];
      }
    };
    Object.defineProperty(ErrorEvent.prototype, "error", { enumerable: true });
    Object.defineProperty(ErrorEvent.prototype, "message", { enumerable: true });
    var MessageEvent = class extends Event {
      /**
       * Create a new `MessageEvent`.
       *
       * @param {String} type The name of the event
       * @param {Object} [options] A dictionary object that allows for setting
       *     attributes via object members of the same name
       * @param {*} [options.data=null] The message content
       */
      constructor(type, options = {}) {
        super(type);
        this[kData] = options.data === void 0 ? null : options.data;
      }
      /**
       * @type {*}
       */
      get data() {
        return this[kData];
      }
    };
    Object.defineProperty(MessageEvent.prototype, "data", { enumerable: true });
    var EventTarget = {
      /**
       * Register an event listener.
       *
       * @param {String} type A string representing the event type to listen for
       * @param {(Function|Object)} handler The listener to add
       * @param {Object} [options] An options object specifies characteristics about
       *     the event listener
       * @param {Boolean} [options.once=false] A `Boolean` indicating that the
       *     listener should be invoked at most once after being added. If `true`,
       *     the listener would be automatically removed when invoked.
       * @public
       */
      addEventListener(type, handler, options = {}) {
        for (const listener of this.listeners(type)) {
          if (!options[kForOnEventAttribute] && listener[kListener] === handler && !listener[kForOnEventAttribute]) {
            return;
          }
        }
        let wrapper;
        if (type === "message") {
          wrapper = function onMessage(data, isBinary) {
            const event = new MessageEvent("message", {
              data: isBinary ? data : data.toString()
            });
            event[kTarget] = this;
            callListener(handler, this, event);
          };
        } else if (type === "close") {
          wrapper = function onClose(code, message) {
            const event = new CloseEvent("close", {
              code,
              reason: message.toString(),
              wasClean: this._closeFrameReceived && this._closeFrameSent
            });
            event[kTarget] = this;
            callListener(handler, this, event);
          };
        } else if (type === "error") {
          wrapper = function onError(error) {
            const event = new ErrorEvent("error", {
              error,
              message: error.message
            });
            event[kTarget] = this;
            callListener(handler, this, event);
          };
        } else if (type === "open") {
          wrapper = function onOpen() {
            const event = new Event("open");
            event[kTarget] = this;
            callListener(handler, this, event);
          };
        } else {
          return;
        }
        wrapper[kForOnEventAttribute] = !!options[kForOnEventAttribute];
        wrapper[kListener] = handler;
        if (options.once) {
          this.once(type, wrapper);
        } else {
          this.on(type, wrapper);
        }
      },
      /**
       * Remove an event listener.
       *
       * @param {String} type A string representing the event type to remove
       * @param {(Function|Object)} handler The listener to remove
       * @public
       */
      removeEventListener(type, handler) {
        for (const listener of this.listeners(type)) {
          if (listener[kListener] === handler && !listener[kForOnEventAttribute]) {
            this.removeListener(type, listener);
            break;
          }
        }
      }
    };
    module2.exports = {
      CloseEvent,
      ErrorEvent,
      Event,
      EventTarget,
      MessageEvent
    };
    function callListener(listener, thisArg, event) {
      if (typeof listener === "object" && listener.handleEvent) {
        listener.handleEvent.call(listener, event);
      } else {
        listener.call(thisArg, event);
      }
    }
  }
});

// node_modules/ws/lib/extension.js
var require_extension = __commonJS({
  "node_modules/ws/lib/extension.js"(exports2, module2) {
    "use strict";
    var { tokenChars } = require_validation();
    function push(dest, name, elem) {
      if (dest[name] === void 0) dest[name] = [elem];
      else dest[name].push(elem);
    }
    function parse(header) {
      const offers = /* @__PURE__ */ Object.create(null);
      let params = /* @__PURE__ */ Object.create(null);
      let mustUnescape = false;
      let isEscaping = false;
      let inQuotes = false;
      let extensionName;
      let paramName;
      let start = -1;
      let code = -1;
      let end = -1;
      let i = 0;
      for (; i < header.length; i++) {
        code = header.charCodeAt(i);
        if (extensionName === void 0) {
          if (end === -1 && tokenChars[code] === 1) {
            if (start === -1) start = i;
          } else if (i !== 0 && (code === 32 || code === 9)) {
            if (end === -1 && start !== -1) end = i;
          } else if (code === 59 || code === 44) {
            if (start === -1) {
              throw new SyntaxError(`Unexpected character at index ${i}`);
            }
            if (end === -1) end = i;
            const name = header.slice(start, end);
            if (code === 44) {
              push(offers, name, params);
              params = /* @__PURE__ */ Object.create(null);
            } else {
              extensionName = name;
            }
            start = end = -1;
          } else {
            throw new SyntaxError(`Unexpected character at index ${i}`);
          }
        } else if (paramName === void 0) {
          if (end === -1 && tokenChars[code] === 1) {
            if (start === -1) start = i;
          } else if (code === 32 || code === 9) {
            if (end === -1 && start !== -1) end = i;
          } else if (code === 59 || code === 44) {
            if (start === -1) {
              throw new SyntaxError(`Unexpected character at index ${i}`);
            }
            if (end === -1) end = i;
            push(params, header.slice(start, end), true);
            if (code === 44) {
              push(offers, extensionName, params);
              params = /* @__PURE__ */ Object.create(null);
              extensionName = void 0;
            }
            start = end = -1;
          } else if (code === 61 && start !== -1 && end === -1) {
            paramName = header.slice(start, i);
            start = end = -1;
          } else {
            throw new SyntaxError(`Unexpected character at index ${i}`);
          }
        } else {
          if (isEscaping) {
            if (tokenChars[code] !== 1) {
              throw new SyntaxError(`Unexpected character at index ${i}`);
            }
            if (start === -1) start = i;
            else if (!mustUnescape) mustUnescape = true;
            isEscaping = false;
          } else if (inQuotes) {
            if (tokenChars[code] === 1) {
              if (start === -1) start = i;
            } else if (code === 34 && start !== -1) {
              inQuotes = false;
              end = i;
            } else if (code === 92) {
              isEscaping = true;
            } else {
              throw new SyntaxError(`Unexpected character at index ${i}`);
            }
          } else if (code === 34 && header.charCodeAt(i - 1) === 61) {
            inQuotes = true;
          } else if (end === -1 && tokenChars[code] === 1) {
            if (start === -1) start = i;
          } else if (start !== -1 && (code === 32 || code === 9)) {
            if (end === -1) end = i;
          } else if (code === 59 || code === 44) {
            if (start === -1) {
              throw new SyntaxError(`Unexpected character at index ${i}`);
            }
            if (end === -1) end = i;
            let value = header.slice(start, end);
            if (mustUnescape) {
              value = value.replace(/\\/g, "");
              mustUnescape = false;
            }
            push(params, paramName, value);
            if (code === 44) {
              push(offers, extensionName, params);
              params = /* @__PURE__ */ Object.create(null);
              extensionName = void 0;
            }
            paramName = void 0;
            start = end = -1;
          } else {
            throw new SyntaxError(`Unexpected character at index ${i}`);
          }
        }
      }
      if (start === -1 || inQuotes || code === 32 || code === 9) {
        throw new SyntaxError("Unexpected end of input");
      }
      if (end === -1) end = i;
      const token = header.slice(start, end);
      if (extensionName === void 0) {
        push(offers, token, params);
      } else {
        if (paramName === void 0) {
          push(params, token, true);
        } else if (mustUnescape) {
          push(params, paramName, token.replace(/\\/g, ""));
        } else {
          push(params, paramName, token);
        }
        push(offers, extensionName, params);
      }
      return offers;
    }
    function format(extensions) {
      return Object.keys(extensions).map((extension) => {
        let configurations = extensions[extension];
        if (!Array.isArray(configurations)) configurations = [configurations];
        return configurations.map((params) => {
          return [extension].concat(
            Object.keys(params).map((k) => {
              let values = params[k];
              if (!Array.isArray(values)) values = [values];
              return values.map((v) => v === true ? k : `${k}=${v}`).join("; ");
            })
          ).join("; ");
        }).join(", ");
      }).join(", ");
    }
    module2.exports = { format, parse };
  }
});

// node_modules/ws/lib/websocket.js
var require_websocket = __commonJS({
  "node_modules/ws/lib/websocket.js"(exports2, module2) {
    "use strict";
    var EventEmitter = require("events");
    var https = require("https");
    var http2 = require("http");
    var net = require("net");
    var tls = require("tls");
    var { randomBytes, createHash } = require("crypto");
    var { Duplex, Readable } = require("stream");
    var { URL } = require("url");
    var PerMessageDeflate = require_permessage_deflate();
    var Receiver2 = require_receiver();
    var Sender2 = require_sender();
    var { isBlob } = require_validation();
    var {
      BINARY_TYPES,
      EMPTY_BUFFER,
      GUID,
      kForOnEventAttribute,
      kListener,
      kStatusCode,
      kWebSocket,
      NOOP
    } = require_constants();
    var {
      EventTarget: { addEventListener, removeEventListener }
    } = require_event_target();
    var { format, parse } = require_extension();
    var { toBuffer } = require_buffer_util();
    var closeTimeout = 30 * 1e3;
    var kAborted = /* @__PURE__ */ Symbol("kAborted");
    var protocolVersions = [8, 13];
    var readyStates = ["CONNECTING", "OPEN", "CLOSING", "CLOSED"];
    var subprotocolRegex = /^[!#$%&'*+\-.0-9A-Z^_`|a-z~]+$/;
    var WebSocket2 = class _WebSocket extends EventEmitter {
      /**
       * Create a new `WebSocket`.
       *
       * @param {(String|URL)} address The URL to which to connect
       * @param {(String|String[])} [protocols] The subprotocols
       * @param {Object} [options] Connection options
       */
      constructor(address, protocols, options) {
        super();
        this._binaryType = BINARY_TYPES[0];
        this._closeCode = 1006;
        this._closeFrameReceived = false;
        this._closeFrameSent = false;
        this._closeMessage = EMPTY_BUFFER;
        this._closeTimer = null;
        this._errorEmitted = false;
        this._extensions = {};
        this._paused = false;
        this._protocol = "";
        this._readyState = _WebSocket.CONNECTING;
        this._receiver = null;
        this._sender = null;
        this._socket = null;
        if (address !== null) {
          this._bufferedAmount = 0;
          this._isServer = false;
          this._redirects = 0;
          if (protocols === void 0) {
            protocols = [];
          } else if (!Array.isArray(protocols)) {
            if (typeof protocols === "object" && protocols !== null) {
              options = protocols;
              protocols = [];
            } else {
              protocols = [protocols];
            }
          }
          initAsClient(this, address, protocols, options);
        } else {
          this._autoPong = options.autoPong;
          this._isServer = true;
        }
      }
      /**
       * For historical reasons, the custom "nodebuffer" type is used by the default
       * instead of "blob".
       *
       * @type {String}
       */
      get binaryType() {
        return this._binaryType;
      }
      set binaryType(type) {
        if (!BINARY_TYPES.includes(type)) return;
        this._binaryType = type;
        if (this._receiver) this._receiver._binaryType = type;
      }
      /**
       * @type {Number}
       */
      get bufferedAmount() {
        if (!this._socket) return this._bufferedAmount;
        return this._socket._writableState.length + this._sender._bufferedBytes;
      }
      /**
       * @type {String}
       */
      get extensions() {
        return Object.keys(this._extensions).join();
      }
      /**
       * @type {Boolean}
       */
      get isPaused() {
        return this._paused;
      }
      /**
       * @type {Function}
       */
      /* istanbul ignore next */
      get onclose() {
        return null;
      }
      /**
       * @type {Function}
       */
      /* istanbul ignore next */
      get onerror() {
        return null;
      }
      /**
       * @type {Function}
       */
      /* istanbul ignore next */
      get onopen() {
        return null;
      }
      /**
       * @type {Function}
       */
      /* istanbul ignore next */
      get onmessage() {
        return null;
      }
      /**
       * @type {String}
       */
      get protocol() {
        return this._protocol;
      }
      /**
       * @type {Number}
       */
      get readyState() {
        return this._readyState;
      }
      /**
       * @type {String}
       */
      get url() {
        return this._url;
      }
      /**
       * Set up the socket and the internal resources.
       *
       * @param {Duplex} socket The network socket between the server and client
       * @param {Buffer} head The first packet of the upgraded stream
       * @param {Object} options Options object
       * @param {Boolean} [options.allowSynchronousEvents=false] Specifies whether
       *     any of the `'message'`, `'ping'`, and `'pong'` events can be emitted
       *     multiple times in the same tick
       * @param {Function} [options.generateMask] The function used to generate the
       *     masking key
       * @param {Number} [options.maxPayload=0] The maximum allowed message size
       * @param {Boolean} [options.skipUTF8Validation=false] Specifies whether or
       *     not to skip UTF-8 validation for text and close messages
       * @private
       */
      setSocket(socket, head, options) {
        const receiver = new Receiver2({
          allowSynchronousEvents: options.allowSynchronousEvents,
          binaryType: this.binaryType,
          extensions: this._extensions,
          isServer: this._isServer,
          maxPayload: options.maxPayload,
          skipUTF8Validation: options.skipUTF8Validation
        });
        const sender = new Sender2(socket, this._extensions, options.generateMask);
        this._receiver = receiver;
        this._sender = sender;
        this._socket = socket;
        receiver[kWebSocket] = this;
        sender[kWebSocket] = this;
        socket[kWebSocket] = this;
        receiver.on("conclude", receiverOnConclude);
        receiver.on("drain", receiverOnDrain);
        receiver.on("error", receiverOnError);
        receiver.on("message", receiverOnMessage);
        receiver.on("ping", receiverOnPing);
        receiver.on("pong", receiverOnPong);
        sender.onerror = senderOnError;
        if (socket.setTimeout) socket.setTimeout(0);
        if (socket.setNoDelay) socket.setNoDelay();
        if (head.length > 0) socket.unshift(head);
        socket.on("close", socketOnClose);
        socket.on("data", socketOnData);
        socket.on("end", socketOnEnd);
        socket.on("error", socketOnError);
        this._readyState = _WebSocket.OPEN;
        this.emit("open");
      }
      /**
       * Emit the `'close'` event.
       *
       * @private
       */
      emitClose() {
        if (!this._socket) {
          this._readyState = _WebSocket.CLOSED;
          this.emit("close", this._closeCode, this._closeMessage);
          return;
        }
        if (this._extensions[PerMessageDeflate.extensionName]) {
          this._extensions[PerMessageDeflate.extensionName].cleanup();
        }
        this._receiver.removeAllListeners();
        this._readyState = _WebSocket.CLOSED;
        this.emit("close", this._closeCode, this._closeMessage);
      }
      /**
       * Start a closing handshake.
       *
       *          +----------+   +-----------+   +----------+
       *     - - -|ws.close()|-->|close frame|-->|ws.close()|- - -
       *    |     +----------+   +-----------+   +----------+     |
       *          +----------+   +-----------+         |
       * CLOSING  |ws.close()|<--|close frame|<--+-----+       CLOSING
       *          +----------+   +-----------+   |
       *    |           |                        |   +---+        |
       *                +------------------------+-->|fin| - - - -
       *    |         +---+                      |   +---+
       *     - - - - -|fin|<---------------------+
       *              +---+
       *
       * @param {Number} [code] Status code explaining why the connection is closing
       * @param {(String|Buffer)} [data] The reason why the connection is
       *     closing
       * @public
       */
      close(code, data) {
        if (this.readyState === _WebSocket.CLOSED) return;
        if (this.readyState === _WebSocket.CONNECTING) {
          const msg = "WebSocket was closed before the connection was established";
          abortHandshake(this, this._req, msg);
          return;
        }
        if (this.readyState === _WebSocket.CLOSING) {
          if (this._closeFrameSent && (this._closeFrameReceived || this._receiver._writableState.errorEmitted)) {
            this._socket.end();
          }
          return;
        }
        this._readyState = _WebSocket.CLOSING;
        this._sender.close(code, data, !this._isServer, (err) => {
          if (err) return;
          this._closeFrameSent = true;
          if (this._closeFrameReceived || this._receiver._writableState.errorEmitted) {
            this._socket.end();
          }
        });
        setCloseTimer(this);
      }
      /**
       * Pause the socket.
       *
       * @public
       */
      pause() {
        if (this.readyState === _WebSocket.CONNECTING || this.readyState === _WebSocket.CLOSED) {
          return;
        }
        this._paused = true;
        this._socket.pause();
      }
      /**
       * Send a ping.
       *
       * @param {*} [data] The data to send
       * @param {Boolean} [mask] Indicates whether or not to mask `data`
       * @param {Function} [cb] Callback which is executed when the ping is sent
       * @public
       */
      ping(data, mask, cb) {
        if (this.readyState === _WebSocket.CONNECTING) {
          throw new Error("WebSocket is not open: readyState 0 (CONNECTING)");
        }
        if (typeof data === "function") {
          cb = data;
          data = mask = void 0;
        } else if (typeof mask === "function") {
          cb = mask;
          mask = void 0;
        }
        if (typeof data === "number") data = data.toString();
        if (this.readyState !== _WebSocket.OPEN) {
          sendAfterClose(this, data, cb);
          return;
        }
        if (mask === void 0) mask = !this._isServer;
        this._sender.ping(data || EMPTY_BUFFER, mask, cb);
      }
      /**
       * Send a pong.
       *
       * @param {*} [data] The data to send
       * @param {Boolean} [mask] Indicates whether or not to mask `data`
       * @param {Function} [cb] Callback which is executed when the pong is sent
       * @public
       */
      pong(data, mask, cb) {
        if (this.readyState === _WebSocket.CONNECTING) {
          throw new Error("WebSocket is not open: readyState 0 (CONNECTING)");
        }
        if (typeof data === "function") {
          cb = data;
          data = mask = void 0;
        } else if (typeof mask === "function") {
          cb = mask;
          mask = void 0;
        }
        if (typeof data === "number") data = data.toString();
        if (this.readyState !== _WebSocket.OPEN) {
          sendAfterClose(this, data, cb);
          return;
        }
        if (mask === void 0) mask = !this._isServer;
        this._sender.pong(data || EMPTY_BUFFER, mask, cb);
      }
      /**
       * Resume the socket.
       *
       * @public
       */
      resume() {
        if (this.readyState === _WebSocket.CONNECTING || this.readyState === _WebSocket.CLOSED) {
          return;
        }
        this._paused = false;
        if (!this._receiver._writableState.needDrain) this._socket.resume();
      }
      /**
       * Send a data message.
       *
       * @param {*} data The message to send
       * @param {Object} [options] Options object
       * @param {Boolean} [options.binary] Specifies whether `data` is binary or
       *     text
       * @param {Boolean} [options.compress] Specifies whether or not to compress
       *     `data`
       * @param {Boolean} [options.fin=true] Specifies whether the fragment is the
       *     last one
       * @param {Boolean} [options.mask] Specifies whether or not to mask `data`
       * @param {Function} [cb] Callback which is executed when data is written out
       * @public
       */
      send(data, options, cb) {
        if (this.readyState === _WebSocket.CONNECTING) {
          throw new Error("WebSocket is not open: readyState 0 (CONNECTING)");
        }
        if (typeof options === "function") {
          cb = options;
          options = {};
        }
        if (typeof data === "number") data = data.toString();
        if (this.readyState !== _WebSocket.OPEN) {
          sendAfterClose(this, data, cb);
          return;
        }
        const opts = {
          binary: typeof data !== "string",
          mask: !this._isServer,
          compress: true,
          fin: true,
          ...options
        };
        if (!this._extensions[PerMessageDeflate.extensionName]) {
          opts.compress = false;
        }
        this._sender.send(data || EMPTY_BUFFER, opts, cb);
      }
      /**
       * Forcibly close the connection.
       *
       * @public
       */
      terminate() {
        if (this.readyState === _WebSocket.CLOSED) return;
        if (this.readyState === _WebSocket.CONNECTING) {
          const msg = "WebSocket was closed before the connection was established";
          abortHandshake(this, this._req, msg);
          return;
        }
        if (this._socket) {
          this._readyState = _WebSocket.CLOSING;
          this._socket.destroy();
        }
      }
    };
    Object.defineProperty(WebSocket2, "CONNECTING", {
      enumerable: true,
      value: readyStates.indexOf("CONNECTING")
    });
    Object.defineProperty(WebSocket2.prototype, "CONNECTING", {
      enumerable: true,
      value: readyStates.indexOf("CONNECTING")
    });
    Object.defineProperty(WebSocket2, "OPEN", {
      enumerable: true,
      value: readyStates.indexOf("OPEN")
    });
    Object.defineProperty(WebSocket2.prototype, "OPEN", {
      enumerable: true,
      value: readyStates.indexOf("OPEN")
    });
    Object.defineProperty(WebSocket2, "CLOSING", {
      enumerable: true,
      value: readyStates.indexOf("CLOSING")
    });
    Object.defineProperty(WebSocket2.prototype, "CLOSING", {
      enumerable: true,
      value: readyStates.indexOf("CLOSING")
    });
    Object.defineProperty(WebSocket2, "CLOSED", {
      enumerable: true,
      value: readyStates.indexOf("CLOSED")
    });
    Object.defineProperty(WebSocket2.prototype, "CLOSED", {
      enumerable: true,
      value: readyStates.indexOf("CLOSED")
    });
    [
      "binaryType",
      "bufferedAmount",
      "extensions",
      "isPaused",
      "protocol",
      "readyState",
      "url"
    ].forEach((property) => {
      Object.defineProperty(WebSocket2.prototype, property, { enumerable: true });
    });
    ["open", "error", "close", "message"].forEach((method) => {
      Object.defineProperty(WebSocket2.prototype, `on${method}`, {
        enumerable: true,
        get() {
          for (const listener of this.listeners(method)) {
            if (listener[kForOnEventAttribute]) return listener[kListener];
          }
          return null;
        },
        set(handler) {
          for (const listener of this.listeners(method)) {
            if (listener[kForOnEventAttribute]) {
              this.removeListener(method, listener);
              break;
            }
          }
          if (typeof handler !== "function") return;
          this.addEventListener(method, handler, {
            [kForOnEventAttribute]: true
          });
        }
      });
    });
    WebSocket2.prototype.addEventListener = addEventListener;
    WebSocket2.prototype.removeEventListener = removeEventListener;
    module2.exports = WebSocket2;
    function initAsClient(websocket, address, protocols, options) {
      const opts = {
        allowSynchronousEvents: true,
        autoPong: true,
        protocolVersion: protocolVersions[1],
        maxPayload: 100 * 1024 * 1024,
        skipUTF8Validation: false,
        perMessageDeflate: true,
        followRedirects: false,
        maxRedirects: 10,
        ...options,
        socketPath: void 0,
        hostname: void 0,
        protocol: void 0,
        timeout: void 0,
        method: "GET",
        host: void 0,
        path: void 0,
        port: void 0
      };
      websocket._autoPong = opts.autoPong;
      if (!protocolVersions.includes(opts.protocolVersion)) {
        throw new RangeError(
          `Unsupported protocol version: ${opts.protocolVersion} (supported versions: ${protocolVersions.join(", ")})`
        );
      }
      let parsedUrl;
      if (address instanceof URL) {
        parsedUrl = address;
      } else {
        try {
          parsedUrl = new URL(address);
        } catch (e) {
          throw new SyntaxError(`Invalid URL: ${address}`);
        }
      }
      if (parsedUrl.protocol === "http:") {
        parsedUrl.protocol = "ws:";
      } else if (parsedUrl.protocol === "https:") {
        parsedUrl.protocol = "wss:";
      }
      websocket._url = parsedUrl.href;
      const isSecure = parsedUrl.protocol === "wss:";
      const isIpcUrl = parsedUrl.protocol === "ws+unix:";
      let invalidUrlMessage;
      if (parsedUrl.protocol !== "ws:" && !isSecure && !isIpcUrl) {
        invalidUrlMessage = `The URL's protocol must be one of "ws:", "wss:", "http:", "https:", or "ws+unix:"`;
      } else if (isIpcUrl && !parsedUrl.pathname) {
        invalidUrlMessage = "The URL's pathname is empty";
      } else if (parsedUrl.hash) {
        invalidUrlMessage = "The URL contains a fragment identifier";
      }
      if (invalidUrlMessage) {
        const err = new SyntaxError(invalidUrlMessage);
        if (websocket._redirects === 0) {
          throw err;
        } else {
          emitErrorAndClose(websocket, err);
          return;
        }
      }
      const defaultPort = isSecure ? 443 : 80;
      const key = randomBytes(16).toString("base64");
      const request = isSecure ? https.request : http2.request;
      const protocolSet = /* @__PURE__ */ new Set();
      let perMessageDeflate;
      opts.createConnection = opts.createConnection || (isSecure ? tlsConnect : netConnect);
      opts.defaultPort = opts.defaultPort || defaultPort;
      opts.port = parsedUrl.port || defaultPort;
      opts.host = parsedUrl.hostname.startsWith("[") ? parsedUrl.hostname.slice(1, -1) : parsedUrl.hostname;
      opts.headers = {
        ...opts.headers,
        "Sec-WebSocket-Version": opts.protocolVersion,
        "Sec-WebSocket-Key": key,
        Connection: "Upgrade",
        Upgrade: "websocket"
      };
      opts.path = parsedUrl.pathname + parsedUrl.search;
      opts.timeout = opts.handshakeTimeout;
      if (opts.perMessageDeflate) {
        perMessageDeflate = new PerMessageDeflate(
          opts.perMessageDeflate !== true ? opts.perMessageDeflate : {},
          false,
          opts.maxPayload
        );
        opts.headers["Sec-WebSocket-Extensions"] = format({
          [PerMessageDeflate.extensionName]: perMessageDeflate.offer()
        });
      }
      if (protocols.length) {
        for (const protocol of protocols) {
          if (typeof protocol !== "string" || !subprotocolRegex.test(protocol) || protocolSet.has(protocol)) {
            throw new SyntaxError(
              "An invalid or duplicated subprotocol was specified"
            );
          }
          protocolSet.add(protocol);
        }
        opts.headers["Sec-WebSocket-Protocol"] = protocols.join(",");
      }
      if (opts.origin) {
        if (opts.protocolVersion < 13) {
          opts.headers["Sec-WebSocket-Origin"] = opts.origin;
        } else {
          opts.headers.Origin = opts.origin;
        }
      }
      if (parsedUrl.username || parsedUrl.password) {
        opts.auth = `${parsedUrl.username}:${parsedUrl.password}`;
      }
      if (isIpcUrl) {
        const parts = opts.path.split(":");
        opts.socketPath = parts[0];
        opts.path = parts[1];
      }
      let req;
      if (opts.followRedirects) {
        if (websocket._redirects === 0) {
          websocket._originalIpc = isIpcUrl;
          websocket._originalSecure = isSecure;
          websocket._originalHostOrSocketPath = isIpcUrl ? opts.socketPath : parsedUrl.host;
          const headers = options && options.headers;
          options = { ...options, headers: {} };
          if (headers) {
            for (const [key2, value] of Object.entries(headers)) {
              options.headers[key2.toLowerCase()] = value;
            }
          }
        } else if (websocket.listenerCount("redirect") === 0) {
          const isSameHost = isIpcUrl ? websocket._originalIpc ? opts.socketPath === websocket._originalHostOrSocketPath : false : websocket._originalIpc ? false : parsedUrl.host === websocket._originalHostOrSocketPath;
          if (!isSameHost || websocket._originalSecure && !isSecure) {
            delete opts.headers.authorization;
            delete opts.headers.cookie;
            if (!isSameHost) delete opts.headers.host;
            opts.auth = void 0;
          }
        }
        if (opts.auth && !options.headers.authorization) {
          options.headers.authorization = "Basic " + Buffer.from(opts.auth).toString("base64");
        }
        req = websocket._req = request(opts);
        if (websocket._redirects) {
          websocket.emit("redirect", websocket.url, req);
        }
      } else {
        req = websocket._req = request(opts);
      }
      if (opts.timeout) {
        req.on("timeout", () => {
          abortHandshake(websocket, req, "Opening handshake has timed out");
        });
      }
      req.on("error", (err) => {
        if (req === null || req[kAborted]) return;
        req = websocket._req = null;
        emitErrorAndClose(websocket, err);
      });
      req.on("response", (res) => {
        const location = res.headers.location;
        const statusCode = res.statusCode;
        if (location && opts.followRedirects && statusCode >= 300 && statusCode < 400) {
          if (++websocket._redirects > opts.maxRedirects) {
            abortHandshake(websocket, req, "Maximum redirects exceeded");
            return;
          }
          req.abort();
          let addr;
          try {
            addr = new URL(location, address);
          } catch (e) {
            const err = new SyntaxError(`Invalid URL: ${location}`);
            emitErrorAndClose(websocket, err);
            return;
          }
          initAsClient(websocket, addr, protocols, options);
        } else if (!websocket.emit("unexpected-response", req, res)) {
          abortHandshake(
            websocket,
            req,
            `Unexpected server response: ${res.statusCode}`
          );
        }
      });
      req.on("upgrade", (res, socket, head) => {
        websocket.emit("upgrade", res);
        if (websocket.readyState !== WebSocket2.CONNECTING) return;
        req = websocket._req = null;
        const upgrade = res.headers.upgrade;
        if (upgrade === void 0 || upgrade.toLowerCase() !== "websocket") {
          abortHandshake(websocket, socket, "Invalid Upgrade header");
          return;
        }
        const digest = createHash("sha1").update(key + GUID).digest("base64");
        if (res.headers["sec-websocket-accept"] !== digest) {
          abortHandshake(websocket, socket, "Invalid Sec-WebSocket-Accept header");
          return;
        }
        const serverProt = res.headers["sec-websocket-protocol"];
        let protError;
        if (serverProt !== void 0) {
          if (!protocolSet.size) {
            protError = "Server sent a subprotocol but none was requested";
          } else if (!protocolSet.has(serverProt)) {
            protError = "Server sent an invalid subprotocol";
          }
        } else if (protocolSet.size) {
          protError = "Server sent no subprotocol";
        }
        if (protError) {
          abortHandshake(websocket, socket, protError);
          return;
        }
        if (serverProt) websocket._protocol = serverProt;
        const secWebSocketExtensions = res.headers["sec-websocket-extensions"];
        if (secWebSocketExtensions !== void 0) {
          if (!perMessageDeflate) {
            const message = "Server sent a Sec-WebSocket-Extensions header but no extension was requested";
            abortHandshake(websocket, socket, message);
            return;
          }
          let extensions;
          try {
            extensions = parse(secWebSocketExtensions);
          } catch (err) {
            const message = "Invalid Sec-WebSocket-Extensions header";
            abortHandshake(websocket, socket, message);
            return;
          }
          const extensionNames = Object.keys(extensions);
          if (extensionNames.length !== 1 || extensionNames[0] !== PerMessageDeflate.extensionName) {
            const message = "Server indicated an extension that was not requested";
            abortHandshake(websocket, socket, message);
            return;
          }
          try {
            perMessageDeflate.accept(extensions[PerMessageDeflate.extensionName]);
          } catch (err) {
            const message = "Invalid Sec-WebSocket-Extensions header";
            abortHandshake(websocket, socket, message);
            return;
          }
          websocket._extensions[PerMessageDeflate.extensionName] = perMessageDeflate;
        }
        websocket.setSocket(socket, head, {
          allowSynchronousEvents: opts.allowSynchronousEvents,
          generateMask: opts.generateMask,
          maxPayload: opts.maxPayload,
          skipUTF8Validation: opts.skipUTF8Validation
        });
      });
      if (opts.finishRequest) {
        opts.finishRequest(req, websocket);
      } else {
        req.end();
      }
    }
    function emitErrorAndClose(websocket, err) {
      websocket._readyState = WebSocket2.CLOSING;
      websocket._errorEmitted = true;
      websocket.emit("error", err);
      websocket.emitClose();
    }
    function netConnect(options) {
      options.path = options.socketPath;
      return net.connect(options);
    }
    function tlsConnect(options) {
      options.path = void 0;
      if (!options.servername && options.servername !== "") {
        options.servername = net.isIP(options.host) ? "" : options.host;
      }
      return tls.connect(options);
    }
    function abortHandshake(websocket, stream, message) {
      websocket._readyState = WebSocket2.CLOSING;
      const err = new Error(message);
      Error.captureStackTrace(err, abortHandshake);
      if (stream.setHeader) {
        stream[kAborted] = true;
        stream.abort();
        if (stream.socket && !stream.socket.destroyed) {
          stream.socket.destroy();
        }
        process.nextTick(emitErrorAndClose, websocket, err);
      } else {
        stream.destroy(err);
        stream.once("error", websocket.emit.bind(websocket, "error"));
        stream.once("close", websocket.emitClose.bind(websocket));
      }
    }
    function sendAfterClose(websocket, data, cb) {
      if (data) {
        const length = isBlob(data) ? data.size : toBuffer(data).length;
        if (websocket._socket) websocket._sender._bufferedBytes += length;
        else websocket._bufferedAmount += length;
      }
      if (cb) {
        const err = new Error(
          `WebSocket is not open: readyState ${websocket.readyState} (${readyStates[websocket.readyState]})`
        );
        process.nextTick(cb, err);
      }
    }
    function receiverOnConclude(code, reason) {
      const websocket = this[kWebSocket];
      websocket._closeFrameReceived = true;
      websocket._closeMessage = reason;
      websocket._closeCode = code;
      if (websocket._socket[kWebSocket] === void 0) return;
      websocket._socket.removeListener("data", socketOnData);
      process.nextTick(resume, websocket._socket);
      if (code === 1005) websocket.close();
      else websocket.close(code, reason);
    }
    function receiverOnDrain() {
      const websocket = this[kWebSocket];
      if (!websocket.isPaused) websocket._socket.resume();
    }
    function receiverOnError(err) {
      const websocket = this[kWebSocket];
      if (websocket._socket[kWebSocket] !== void 0) {
        websocket._socket.removeListener("data", socketOnData);
        process.nextTick(resume, websocket._socket);
        websocket.close(err[kStatusCode]);
      }
      if (!websocket._errorEmitted) {
        websocket._errorEmitted = true;
        websocket.emit("error", err);
      }
    }
    function receiverOnFinish() {
      this[kWebSocket].emitClose();
    }
    function receiverOnMessage(data, isBinary) {
      this[kWebSocket].emit("message", data, isBinary);
    }
    function receiverOnPing(data) {
      const websocket = this[kWebSocket];
      if (websocket._autoPong) websocket.pong(data, !this._isServer, NOOP);
      websocket.emit("ping", data);
    }
    function receiverOnPong(data) {
      this[kWebSocket].emit("pong", data);
    }
    function resume(stream) {
      stream.resume();
    }
    function senderOnError(err) {
      const websocket = this[kWebSocket];
      if (websocket.readyState === WebSocket2.CLOSED) return;
      if (websocket.readyState === WebSocket2.OPEN) {
        websocket._readyState = WebSocket2.CLOSING;
        setCloseTimer(websocket);
      }
      this._socket.end();
      if (!websocket._errorEmitted) {
        websocket._errorEmitted = true;
        websocket.emit("error", err);
      }
    }
    function setCloseTimer(websocket) {
      websocket._closeTimer = setTimeout(
        websocket._socket.destroy.bind(websocket._socket),
        closeTimeout
      );
    }
    function socketOnClose() {
      const websocket = this[kWebSocket];
      this.removeListener("close", socketOnClose);
      this.removeListener("data", socketOnData);
      this.removeListener("end", socketOnEnd);
      websocket._readyState = WebSocket2.CLOSING;
      let chunk;
      if (!this._readableState.endEmitted && !websocket._closeFrameReceived && !websocket._receiver._writableState.errorEmitted && (chunk = websocket._socket.read()) !== null) {
        websocket._receiver.write(chunk);
      }
      websocket._receiver.end();
      this[kWebSocket] = void 0;
      clearTimeout(websocket._closeTimer);
      if (websocket._receiver._writableState.finished || websocket._receiver._writableState.errorEmitted) {
        websocket.emitClose();
      } else {
        websocket._receiver.on("error", receiverOnFinish);
        websocket._receiver.on("finish", receiverOnFinish);
      }
    }
    function socketOnData(chunk) {
      if (!this[kWebSocket]._receiver.write(chunk)) {
        this.pause();
      }
    }
    function socketOnEnd() {
      const websocket = this[kWebSocket];
      websocket._readyState = WebSocket2.CLOSING;
      websocket._receiver.end();
      this.end();
    }
    function socketOnError() {
      const websocket = this[kWebSocket];
      this.removeListener("error", socketOnError);
      this.on("error", NOOP);
      if (websocket) {
        websocket._readyState = WebSocket2.CLOSING;
        this.destroy();
      }
    }
  }
});

// node_modules/ws/lib/stream.js
var require_stream = __commonJS({
  "node_modules/ws/lib/stream.js"(exports2, module2) {
    "use strict";
    var WebSocket2 = require_websocket();
    var { Duplex } = require("stream");
    function emitClose(stream) {
      stream.emit("close");
    }
    function duplexOnEnd() {
      if (!this.destroyed && this._writableState.finished) {
        this.destroy();
      }
    }
    function duplexOnError(err) {
      this.removeListener("error", duplexOnError);
      this.destroy();
      if (this.listenerCount("error") === 0) {
        this.emit("error", err);
      }
    }
    function createWebSocketStream2(ws, options) {
      let terminateOnDestroy = true;
      const duplex = new Duplex({
        ...options,
        autoDestroy: false,
        emitClose: false,
        objectMode: false,
        writableObjectMode: false
      });
      ws.on("message", function message(msg, isBinary) {
        const data = !isBinary && duplex._readableState.objectMode ? msg.toString() : msg;
        if (!duplex.push(data)) ws.pause();
      });
      ws.once("error", function error(err) {
        if (duplex.destroyed) return;
        terminateOnDestroy = false;
        duplex.destroy(err);
      });
      ws.once("close", function close() {
        if (duplex.destroyed) return;
        duplex.push(null);
      });
      duplex._destroy = function(err, callback) {
        if (ws.readyState === ws.CLOSED) {
          callback(err);
          process.nextTick(emitClose, duplex);
          return;
        }
        let called = false;
        ws.once("error", function error(err2) {
          called = true;
          callback(err2);
        });
        ws.once("close", function close() {
          if (!called) callback(err);
          process.nextTick(emitClose, duplex);
        });
        if (terminateOnDestroy) ws.terminate();
      };
      duplex._final = function(callback) {
        if (ws.readyState === ws.CONNECTING) {
          ws.once("open", function open() {
            duplex._final(callback);
          });
          return;
        }
        if (ws._socket === null) return;
        if (ws._socket._writableState.finished) {
          callback();
          if (duplex._readableState.endEmitted) duplex.destroy();
        } else {
          ws._socket.once("finish", function finish() {
            callback();
          });
          ws.close();
        }
      };
      duplex._read = function() {
        if (ws.isPaused) ws.resume();
      };
      duplex._write = function(chunk, encoding, callback) {
        if (ws.readyState === ws.CONNECTING) {
          ws.once("open", function open() {
            duplex._write(chunk, encoding, callback);
          });
          return;
        }
        ws.send(chunk, callback);
      };
      duplex.on("end", duplexOnEnd);
      duplex.on("error", duplexOnError);
      return duplex;
    }
    module2.exports = createWebSocketStream2;
  }
});

// node_modules/ws/lib/subprotocol.js
var require_subprotocol = __commonJS({
  "node_modules/ws/lib/subprotocol.js"(exports2, module2) {
    "use strict";
    var { tokenChars } = require_validation();
    function parse(header) {
      const protocols = /* @__PURE__ */ new Set();
      let start = -1;
      let end = -1;
      let i = 0;
      for (i; i < header.length; i++) {
        const code = header.charCodeAt(i);
        if (end === -1 && tokenChars[code] === 1) {
          if (start === -1) start = i;
        } else if (i !== 0 && (code === 32 || code === 9)) {
          if (end === -1 && start !== -1) end = i;
        } else if (code === 44) {
          if (start === -1) {
            throw new SyntaxError(`Unexpected character at index ${i}`);
          }
          if (end === -1) end = i;
          const protocol2 = header.slice(start, end);
          if (protocols.has(protocol2)) {
            throw new SyntaxError(`The "${protocol2}" subprotocol is duplicated`);
          }
          protocols.add(protocol2);
          start = end = -1;
        } else {
          throw new SyntaxError(`Unexpected character at index ${i}`);
        }
      }
      if (start === -1 || end !== -1) {
        throw new SyntaxError("Unexpected end of input");
      }
      const protocol = header.slice(start, i);
      if (protocols.has(protocol)) {
        throw new SyntaxError(`The "${protocol}" subprotocol is duplicated`);
      }
      protocols.add(protocol);
      return protocols;
    }
    module2.exports = { parse };
  }
});

// node_modules/ws/lib/websocket-server.js
var require_websocket_server = __commonJS({
  "node_modules/ws/lib/websocket-server.js"(exports2, module2) {
    "use strict";
    var EventEmitter = require("events");
    var http2 = require("http");
    var { Duplex } = require("stream");
    var { createHash } = require("crypto");
    var extension = require_extension();
    var PerMessageDeflate = require_permessage_deflate();
    var subprotocol = require_subprotocol();
    var WebSocket2 = require_websocket();
    var { GUID, kWebSocket } = require_constants();
    var keyRegex = /^[+/0-9A-Za-z]{22}==$/;
    var RUNNING = 0;
    var CLOSING = 1;
    var CLOSED = 2;
    var WebSocketServer2 = class extends EventEmitter {
      /**
       * Create a `WebSocketServer` instance.
       *
       * @param {Object} options Configuration options
       * @param {Boolean} [options.allowSynchronousEvents=true] Specifies whether
       *     any of the `'message'`, `'ping'`, and `'pong'` events can be emitted
       *     multiple times in the same tick
       * @param {Boolean} [options.autoPong=true] Specifies whether or not to
       *     automatically send a pong in response to a ping
       * @param {Number} [options.backlog=511] The maximum length of the queue of
       *     pending connections
       * @param {Boolean} [options.clientTracking=true] Specifies whether or not to
       *     track clients
       * @param {Function} [options.handleProtocols] A hook to handle protocols
       * @param {String} [options.host] The hostname where to bind the server
       * @param {Number} [options.maxPayload=104857600] The maximum allowed message
       *     size
       * @param {Boolean} [options.noServer=false] Enable no server mode
       * @param {String} [options.path] Accept only connections matching this path
       * @param {(Boolean|Object)} [options.perMessageDeflate=false] Enable/disable
       *     permessage-deflate
       * @param {Number} [options.port] The port where to bind the server
       * @param {(http.Server|https.Server)} [options.server] A pre-created HTTP/S
       *     server to use
       * @param {Boolean} [options.skipUTF8Validation=false] Specifies whether or
       *     not to skip UTF-8 validation for text and close messages
       * @param {Function} [options.verifyClient] A hook to reject connections
       * @param {Function} [options.WebSocket=WebSocket] Specifies the `WebSocket`
       *     class to use. It must be the `WebSocket` class or class that extends it
       * @param {Function} [callback] A listener for the `listening` event
       */
      constructor(options, callback) {
        super();
        options = {
          allowSynchronousEvents: true,
          autoPong: true,
          maxPayload: 100 * 1024 * 1024,
          skipUTF8Validation: false,
          perMessageDeflate: false,
          handleProtocols: null,
          clientTracking: true,
          verifyClient: null,
          noServer: false,
          backlog: null,
          // use default (511 as implemented in net.js)
          server: null,
          host: null,
          path: null,
          port: null,
          WebSocket: WebSocket2,
          ...options
        };
        if (options.port == null && !options.server && !options.noServer || options.port != null && (options.server || options.noServer) || options.server && options.noServer) {
          throw new TypeError(
            'One and only one of the "port", "server", or "noServer" options must be specified'
          );
        }
        if (options.port != null) {
          this._server = http2.createServer((req, res) => {
            const body = http2.STATUS_CODES[426];
            res.writeHead(426, {
              "Content-Length": body.length,
              "Content-Type": "text/plain"
            });
            res.end(body);
          });
          this._server.listen(
            options.port,
            options.host,
            options.backlog,
            callback
          );
        } else if (options.server) {
          this._server = options.server;
        }
        if (this._server) {
          const emitConnection = this.emit.bind(this, "connection");
          this._removeListeners = addListeners(this._server, {
            listening: this.emit.bind(this, "listening"),
            error: this.emit.bind(this, "error"),
            upgrade: (req, socket, head) => {
              this.handleUpgrade(req, socket, head, emitConnection);
            }
          });
        }
        if (options.perMessageDeflate === true) options.perMessageDeflate = {};
        if (options.clientTracking) {
          this.clients = /* @__PURE__ */ new Set();
          this._shouldEmitClose = false;
        }
        this.options = options;
        this._state = RUNNING;
      }
      /**
       * Returns the bound address, the address family name, and port of the server
       * as reported by the operating system if listening on an IP socket.
       * If the server is listening on a pipe or UNIX domain socket, the name is
       * returned as a string.
       *
       * @return {(Object|String|null)} The address of the server
       * @public
       */
      address() {
        if (this.options.noServer) {
          throw new Error('The server is operating in "noServer" mode');
        }
        if (!this._server) return null;
        return this._server.address();
      }
      /**
       * Stop the server from accepting new connections and emit the `'close'` event
       * when all existing connections are closed.
       *
       * @param {Function} [cb] A one-time listener for the `'close'` event
       * @public
       */
      close(cb) {
        if (this._state === CLOSED) {
          if (cb) {
            this.once("close", () => {
              cb(new Error("The server is not running"));
            });
          }
          process.nextTick(emitClose, this);
          return;
        }
        if (cb) this.once("close", cb);
        if (this._state === CLOSING) return;
        this._state = CLOSING;
        if (this.options.noServer || this.options.server) {
          if (this._server) {
            this._removeListeners();
            this._removeListeners = this._server = null;
          }
          if (this.clients) {
            if (!this.clients.size) {
              process.nextTick(emitClose, this);
            } else {
              this._shouldEmitClose = true;
            }
          } else {
            process.nextTick(emitClose, this);
          }
        } else {
          const server = this._server;
          this._removeListeners();
          this._removeListeners = this._server = null;
          server.close(() => {
            emitClose(this);
          });
        }
      }
      /**
       * See if a given request should be handled by this server instance.
       *
       * @param {http.IncomingMessage} req Request object to inspect
       * @return {Boolean} `true` if the request is valid, else `false`
       * @public
       */
      shouldHandle(req) {
        if (this.options.path) {
          const index = req.url.indexOf("?");
          const pathname = index !== -1 ? req.url.slice(0, index) : req.url;
          if (pathname !== this.options.path) return false;
        }
        return true;
      }
      /**
       * Handle a HTTP Upgrade request.
       *
       * @param {http.IncomingMessage} req The request object
       * @param {Duplex} socket The network socket between the server and client
       * @param {Buffer} head The first packet of the upgraded stream
       * @param {Function} cb Callback
       * @public
       */
      handleUpgrade(req, socket, head, cb) {
        socket.on("error", socketOnError);
        const key = req.headers["sec-websocket-key"];
        const upgrade = req.headers.upgrade;
        const version = +req.headers["sec-websocket-version"];
        if (req.method !== "GET") {
          const message = "Invalid HTTP method";
          abortHandshakeOrEmitwsClientError(this, req, socket, 405, message);
          return;
        }
        if (upgrade === void 0 || upgrade.toLowerCase() !== "websocket") {
          const message = "Invalid Upgrade header";
          abortHandshakeOrEmitwsClientError(this, req, socket, 400, message);
          return;
        }
        if (key === void 0 || !keyRegex.test(key)) {
          const message = "Missing or invalid Sec-WebSocket-Key header";
          abortHandshakeOrEmitwsClientError(this, req, socket, 400, message);
          return;
        }
        if (version !== 13 && version !== 8) {
          const message = "Missing or invalid Sec-WebSocket-Version header";
          abortHandshakeOrEmitwsClientError(this, req, socket, 400, message, {
            "Sec-WebSocket-Version": "13, 8"
          });
          return;
        }
        if (!this.shouldHandle(req)) {
          abortHandshake(socket, 400);
          return;
        }
        const secWebSocketProtocol = req.headers["sec-websocket-protocol"];
        let protocols = /* @__PURE__ */ new Set();
        if (secWebSocketProtocol !== void 0) {
          try {
            protocols = subprotocol.parse(secWebSocketProtocol);
          } catch (err) {
            const message = "Invalid Sec-WebSocket-Protocol header";
            abortHandshakeOrEmitwsClientError(this, req, socket, 400, message);
            return;
          }
        }
        const secWebSocketExtensions = req.headers["sec-websocket-extensions"];
        const extensions = {};
        if (this.options.perMessageDeflate && secWebSocketExtensions !== void 0) {
          const perMessageDeflate = new PerMessageDeflate(
            this.options.perMessageDeflate,
            true,
            this.options.maxPayload
          );
          try {
            const offers = extension.parse(secWebSocketExtensions);
            if (offers[PerMessageDeflate.extensionName]) {
              perMessageDeflate.accept(offers[PerMessageDeflate.extensionName]);
              extensions[PerMessageDeflate.extensionName] = perMessageDeflate;
            }
          } catch (err) {
            const message = "Invalid or unacceptable Sec-WebSocket-Extensions header";
            abortHandshakeOrEmitwsClientError(this, req, socket, 400, message);
            return;
          }
        }
        if (this.options.verifyClient) {
          const info = {
            origin: req.headers[`${version === 8 ? "sec-websocket-origin" : "origin"}`],
            secure: !!(req.socket.authorized || req.socket.encrypted),
            req
          };
          if (this.options.verifyClient.length === 2) {
            this.options.verifyClient(info, (verified, code, message, headers) => {
              if (!verified) {
                return abortHandshake(socket, code || 401, message, headers);
              }
              this.completeUpgrade(
                extensions,
                key,
                protocols,
                req,
                socket,
                head,
                cb
              );
            });
            return;
          }
          if (!this.options.verifyClient(info)) return abortHandshake(socket, 401);
        }
        this.completeUpgrade(extensions, key, protocols, req, socket, head, cb);
      }
      /**
       * Upgrade the connection to WebSocket.
       *
       * @param {Object} extensions The accepted extensions
       * @param {String} key The value of the `Sec-WebSocket-Key` header
       * @param {Set} protocols The subprotocols
       * @param {http.IncomingMessage} req The request object
       * @param {Duplex} socket The network socket between the server and client
       * @param {Buffer} head The first packet of the upgraded stream
       * @param {Function} cb Callback
       * @throws {Error} If called more than once with the same socket
       * @private
       */
      completeUpgrade(extensions, key, protocols, req, socket, head, cb) {
        if (!socket.readable || !socket.writable) return socket.destroy();
        if (socket[kWebSocket]) {
          throw new Error(
            "server.handleUpgrade() was called more than once with the same socket, possibly due to a misconfiguration"
          );
        }
        if (this._state > RUNNING) return abortHandshake(socket, 503);
        const digest = createHash("sha1").update(key + GUID).digest("base64");
        const headers = [
          "HTTP/1.1 101 Switching Protocols",
          "Upgrade: websocket",
          "Connection: Upgrade",
          `Sec-WebSocket-Accept: ${digest}`
        ];
        const ws = new this.options.WebSocket(null, void 0, this.options);
        if (protocols.size) {
          const protocol = this.options.handleProtocols ? this.options.handleProtocols(protocols, req) : protocols.values().next().value;
          if (protocol) {
            headers.push(`Sec-WebSocket-Protocol: ${protocol}`);
            ws._protocol = protocol;
          }
        }
        if (extensions[PerMessageDeflate.extensionName]) {
          const params = extensions[PerMessageDeflate.extensionName].params;
          const value = extension.format({
            [PerMessageDeflate.extensionName]: [params]
          });
          headers.push(`Sec-WebSocket-Extensions: ${value}`);
          ws._extensions = extensions;
        }
        this.emit("headers", headers, req);
        socket.write(headers.concat("\r\n").join("\r\n"));
        socket.removeListener("error", socketOnError);
        ws.setSocket(socket, head, {
          allowSynchronousEvents: this.options.allowSynchronousEvents,
          maxPayload: this.options.maxPayload,
          skipUTF8Validation: this.options.skipUTF8Validation
        });
        if (this.clients) {
          this.clients.add(ws);
          ws.on("close", () => {
            this.clients.delete(ws);
            if (this._shouldEmitClose && !this.clients.size) {
              process.nextTick(emitClose, this);
            }
          });
        }
        cb(ws, req);
      }
    };
    module2.exports = WebSocketServer2;
    function addListeners(server, map) {
      for (const event of Object.keys(map)) server.on(event, map[event]);
      return function removeListeners() {
        for (const event of Object.keys(map)) {
          server.removeListener(event, map[event]);
        }
      };
    }
    function emitClose(server) {
      server._state = CLOSED;
      server.emit("close");
    }
    function socketOnError() {
      this.destroy();
    }
    function abortHandshake(socket, code, message, headers) {
      message = message || http2.STATUS_CODES[code];
      headers = {
        Connection: "close",
        "Content-Type": "text/html",
        "Content-Length": Buffer.byteLength(message),
        ...headers
      };
      socket.once("finish", socket.destroy);
      socket.end(
        `HTTP/1.1 ${code} ${http2.STATUS_CODES[code]}\r
` + Object.keys(headers).map((h) => `${h}: ${headers[h]}`).join("\r\n") + "\r\n\r\n" + message
      );
    }
    function abortHandshakeOrEmitwsClientError(server, req, socket, code, message, headers) {
      if (server.listenerCount("wsClientError")) {
        const err = new Error(message);
        Error.captureStackTrace(err, abortHandshakeOrEmitwsClientError);
        server.emit("wsClientError", err, socket, req);
      } else {
        abortHandshake(socket, code, message, headers);
      }
    }
  }
});

// src/main/main.ts
var import_electron = require("electron");
var import_node_path = __toESM(require("node:path"), 1);
var import_node_fs = __toESM(require("node:fs"), 1);
var import_node_http = __toESM(require("node:http"), 1);
var import_node_os = __toESM(require("node:os"), 1);
var import_node_child_process = require("node:child_process");

// node_modules/ws/wrapper.mjs
var import_stream = __toESM(require_stream(), 1);
var import_receiver = __toESM(require_receiver(), 1);
var import_sender = __toESM(require_sender(), 1);
var import_websocket = __toESM(require_websocket(), 1);
var import_websocket_server = __toESM(require_websocket_server(), 1);

// src/main/main.ts
var MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".gif": "image/gif",
  ".svg": "image/svg+xml",
  ".ico": "image/x-icon",
  ".wav": "audio/wav",
  ".mp3": "audio/mpeg",
  ".ogg": "audio/ogg",
  ".woff": "font/woff",
  ".woff2": "font/woff2",
  ".ttf": "font/ttf",
  ".moc3": "application/octet-stream",
  ".vrm": "application/octet-stream",
  ".glb": "model/gltf-binary",
  ".wasm": "application/wasm",
  ".map": "application/json"
};
var staticServer = null;
var staticPort = 0;
function startStaticServer() {
  const distDir = import_node_path.default.join(__dirname, "..", "dist");
  return new Promise((resolve) => {
    const server = import_node_http.default.createServer((req, res) => {
      try {
        const urlPath = decodeURIComponent((req.url || "/").split("?")[0]);
        const relative = urlPath === "/" ? "index.html" : urlPath.replace(/^\/+/, "");
        const filePath = import_node_path.default.normalize(import_node_path.default.join(distDir, relative));
        if (!filePath.startsWith(distDir)) {
          res.writeHead(403);
          res.end("forbidden");
          return;
        }
        import_node_fs.default.stat(filePath, (err, stat) => {
          if (err || !stat.isFile()) {
            res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
            res.end("not found");
            return;
          }
          const ext = import_node_path.default.extname(filePath).toLowerCase();
          res.writeHead(200, {
            "Content-Type": MIME_TYPES[ext] || "application/octet-stream",
            "Content-Length": stat.size,
            "Cache-Control": "no-cache"
          });
          import_node_fs.default.createReadStream(filePath).pipe(res);
        });
      } catch {
        res.writeHead(500);
        res.end("error");
      }
    });
    server.on("error", (err) => {
      log("static server error", String(err));
      resolve(0);
    });
    server.listen(0, "127.0.0.1", () => {
      const address = server.address();
      staticPort = typeof address === "object" && address ? address.port : 0;
      staticServer = server;
      log("static server on", staticPort);
      resolve(staticPort);
    });
  });
}
var PACKAGED = import_electron.app.isPackaged;
var XDG_DATA_HOME = process.env.XDG_DATA_HOME || import_node_path.default.join(import_node_os.default.homedir(), ".local", "share");
var PACKAGED_HOME = import_node_path.default.join(XDG_DATA_HOME, "charmy");
var ROOT = process.env.CHARMY_ROOT || (PACKAGED ? import_node_path.default.join(PACKAGED_HOME, "runtime") : import_node_path.default.resolve(__dirname, "../../.."));
var DATA_DIR = process.env.CHARMY_DATA_DIR || (PACKAGED ? import_node_path.default.join(PACKAGED_HOME, "data") : import_node_path.default.join(ROOT, "data"));
var PACKS_DIR = process.env.CHARMY_PACKS_DIR || import_node_path.default.join(ROOT, "packs", "companions");
var RUNTIME_FILE = import_node_path.default.join(DATA_DIR, "runtime.json");
var POSITION_FILE = import_node_path.default.join(DATA_DIR, "overlay-position.json");
var LOGS_DIR = import_node_path.default.join(DATA_DIR, "logs");
function xdgConfigHome() {
  return process.env.XDG_CONFIG_HOME || import_node_path.default.join(import_node_os.default.homedir(), ".config");
}
function xdgDataHome() {
  return XDG_DATA_HOME;
}
function autostartFilePath() {
  return import_node_path.default.join(xdgConfigHome(), "autostart", "charmy.desktop");
}
function menuEntryPath() {
  return import_node_path.default.join(xdgDataHome(), "applications", "charmy.desktop");
}
function desktopExecCommand() {
  if (process.env.APPIMAGE) return `"${process.env.APPIMAGE}"`;
  if (import_electron.app.isPackaged) return `"${process.execPath}"`;
  return `"${import_node_path.default.join(ROOT, "scripts", "run.sh")}"`;
}
function autostartDesktopEntry() {
  return [
    "[Desktop Entry]",
    "Type=Application",
    "Version=1.0",
    "Name=Charmy",
    "Comment=Desktop anime companion (Live2D/VRM, japanski glos TTS, pamiec)",
    `Exec=${desktopExecCommand()}`,
    `Path=${ROOT}`,
    "Icon=charmy",
    "Terminal=false",
    "Categories=AudioVideo;Utility;",
    "StartupNotify=false",
    "StartupWMClass=charmy",
    "X-GNOME-Autostart-enabled=true",
    "X-GNOME-Autostart-Delay=8",
    ""
  ].join("\n");
}
function displayPath(p) {
  const home = import_node_os.default.homedir();
  return home ? p.split(home + import_node_path.default.sep).join("~" + import_node_path.default.sep) : p;
}
function getAutostartInfo() {
  const file = autostartFilePath();
  const menu = menuEntryPath();
  return {
    enabled: import_node_fs.default.existsSync(file),
    path: displayPath(file),
    exec: displayPath(desktopExecCommand()),
    menuEntry: import_node_fs.default.existsSync(menu),
    menuPath: displayPath(menu)
  };
}
var DEV = process.env.CHARMY_DEV === "1";
var DEV_URL = "http://localhost:5273";
var NO_SPAWN = process.env.CHARMY_NO_SPAWN === "1";
var OVERLAY_W = 560;
var OVERLAY_H = 760;
import_node_fs.default.mkdirSync(DATA_DIR, { recursive: true });
import_node_fs.default.mkdirSync(LOGS_DIR, { recursive: true });
function log(...args) {
  const line = `[${(/* @__PURE__ */ new Date()).toISOString()}] ${args.map((a) => typeof a === "string" ? a : JSON.stringify(a)).join(" ")}
`;
  try {
    import_node_fs.default.appendFileSync(import_node_path.default.join(LOGS_DIR, "desktop.log"), line);
  } catch {
  }
  if (process.env.CHARMY_VERBOSE === "1") console.log(line.trimEnd());
}
function seedPackagedHome() {
  if (!PACKAGED) return;
  try {
    import_node_fs.default.mkdirSync(LOGS_DIR, { recursive: true });
    const resRoot = import_node_path.default.join(process.resourcesPath, "root");
    if (!process.env.CHARMY_ROOT && import_node_fs.default.existsSync(resRoot)) {
      import_node_fs.default.mkdirSync(ROOT, { recursive: true });
      import_node_fs.default.cpSync(resRoot, ROOT, { recursive: true, force: false, errorOnExist: false });
      try {
        import_node_fs.default.chmodSync(import_node_path.default.join(ROOT, "scripts", "run.sh"), 493);
      } catch {
      }
    }
    const seedData = import_node_path.default.join(process.resourcesPath, "seed-data");
    if (import_node_fs.default.existsSync(seedData)) {
      import_node_fs.default.mkdirSync(DATA_DIR, { recursive: true });
      import_node_fs.default.cpSync(seedData, DATA_DIR, { recursive: true, force: false, errorOnExist: false });
    }
    log("packaged home ready; runtime =", ROOT, "data =", DATA_DIR);
  } catch (err) {
    log("seed packaged home failed", String(err));
  }
}
var sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
var spawnedCore = null;
var coreOnline = false;
function readRuntime() {
  try {
    const raw = JSON.parse(import_node_fs.default.readFileSync(RUNTIME_FILE, "utf8"));
    if (typeof raw.port === "number" && typeof raw.token === "string") return raw;
  } catch {
  }
  return null;
}
function httpHealth(port) {
  return new Promise((resolve) => {
    const req = import_node_http.default.get({ host: "127.0.0.1", port, path: "/health", timeout: 700 }, (res) => {
      let body = "";
      res.on("data", (c) => body += c);
      res.on("end", () => {
        try {
          resolve(JSON.parse(body).ok === true);
        } catch {
          resolve(false);
        }
      });
    });
    req.on("error", () => resolve(false));
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
  });
}
async function runtimeAlive() {
  const rt = readRuntime();
  if (!rt) return null;
  const ok = await httpHealth(rt.port);
  return ok ? rt : null;
}
function findUv() {
  const candidates = [process.env.CHARMY_UV, "/usr/bin/uv", "/usr/local/bin/uv", import_node_path.default.join(process.env.HOME || "", ".local/bin/uv")];
  for (const c of candidates) {
    if (c && import_node_fs.default.existsSync(c)) return c;
  }
  return "uv";
}
async function ensureCore() {
  const existing = await runtimeAlive();
  if (existing) {
    coreOnline = true;
    log("core already running on port", existing.port);
    return existing;
  }
  if (NO_SPAWN) return null;
  const coreDir = import_node_path.default.join(ROOT, "services", "core");
  if (!import_node_fs.default.existsSync(coreDir)) {
    log("core directory missing, not spawning:", coreDir);
    return null;
  }
  import_node_fs.default.mkdirSync(LOGS_DIR, { recursive: true });
  const logFile = import_node_path.default.join(LOGS_DIR, "core.log");
  const fd = import_node_fs.default.openSync(logFile, "a");
  log("spawning core: uv run --project services/core --extra asr charmyd");
  try {
    spawnedCore = (0, import_node_child_process.spawn)(findUv(), ["run", "--project", "services/core", "--extra", "asr", "charmyd"], {
      cwd: ROOT,
      env: {
        ...process.env,
        CHARMY_DATA_DIR: DATA_DIR,
        CHARMY_REPO_ROOT: ROOT
      },
      stdio: ["ignore", fd, fd]
    });
    spawnedCore.on("exit", (code) => {
      log("core exited with code", code);
      coreOnline = false;
      spawnedCore = null;
    });
  } catch (err) {
    log("failed to spawn core", String(err));
    return null;
  }
  const deadline = Date.now() + 12e4;
  while (Date.now() < deadline) {
    const rt = await runtimeAlive();
    if (rt) {
      coreOnline = true;
      log("core ready on port", rt.port);
      return rt;
    }
    await sleep(400);
  }
  log("core did not become ready in time");
  return null;
}
var PANEL_W = 1120;
var PANEL_H = 820;
var OVERLAY_EDGE_SAFE = 12;
var OVERLAY_BOTTOM_SAFE = 48;
function clampOverlayToDisplay(x, y) {
  const center = { x: x + OVERLAY_W / 2, y: y + OVERLAY_H / 2 };
  const display = import_electron.screen.getDisplayNearestPoint({ x: Math.round(center.x), y: Math.round(center.y) });
  const work = display.workArea;
  const bounds = display.bounds;
  const minX = Math.max(work.x, bounds.x) + OVERLAY_EDGE_SAFE;
  const maxX = Math.min(work.x + work.width, bounds.x + bounds.width) - OVERLAY_EDGE_SAFE - OVERLAY_W;
  const minY = Math.max(work.y, bounds.y) + OVERLAY_EDGE_SAFE;
  const maxY = Math.min(work.y + work.height, bounds.y + bounds.height) - OVERLAY_BOTTOM_SAFE - OVERLAY_H;
  return {
    x: Math.round(Math.min(Math.max(x, minX), Math.max(minX, maxX))),
    y: Math.round(Math.min(Math.max(y, minY), Math.max(minY, maxY)))
  };
}
function defaultOverlayBounds() {
  const area = import_electron.screen.getPrimaryDisplay().workArea;
  return clampOverlayToDisplay(
    area.x + area.width - OVERLAY_W - 28,
    area.y + area.height - OVERLAY_BOTTOM_SAFE - OVERLAY_H - 8
  );
}
function loadPosition() {
  try {
    const raw = JSON.parse(import_node_fs.default.readFileSync(POSITION_FILE, "utf8"));
    if (typeof raw.x !== "number" || typeof raw.y !== "number") return null;
    return clampOverlayToDisplay(raw.x, raw.y);
  } catch {
    return null;
  }
}
function panelWindowBounds() {
  const display = import_electron.screen.getPrimaryDisplay();
  const work = display.workArea;
  const bounds = display.bounds;
  const availW = Math.min(work.width, bounds.width);
  const availH = Math.min(work.height, bounds.height);
  const width = Math.max(640, Math.min(PANEL_W, availW - 48));
  const height = Math.max(560, Math.min(PANEL_H, availH - 80));
  const x = Math.max(work.x, bounds.x) + Math.max(0, Math.floor((availW - width) / 2));
  const y = Math.max(work.y, bounds.y) + Math.max(12, Math.floor((availH - height - 40) / 2));
  return { x, y, width, height };
}
function writePosition(x, y) {
  try {
    import_node_fs.default.writeFileSync(POSITION_FILE, JSON.stringify({ x, y }), { mode: 384 });
  } catch (err) {
    log("could not save overlay position", String(err));
  }
}
function savePosition() {
  if (!overlayWin) return;
  const b = overlayWin.getBounds();
  const clamped = clampOverlayToDisplay(b.x, b.y);
  if (clamped.x !== b.x || clamped.y !== b.y) {
    overlayWin.setBounds({ ...b, ...clamped }, false);
  }
  writePosition(clamped.x, clamped.y);
}
var panelWin = null;
var overlayWin = null;
var tray = null;
var overlayInteractive = false;
var overlayDragOrigin = null;
var overlayDragTarget = null;
var windowLoads = {
  panel: Promise.resolve(),
  overlay: Promise.resolve()
};
function loadPage(win, page, query = "") {
  return new Promise((resolve) => {
    const done = () => resolve();
    win.webContents.once("did-finish-load", done);
    if (DEV) {
      void win.loadURL(`${DEV_URL}/${page}${query}`);
    } else {
      void win.loadURL(`http://127.0.0.1:${staticPort}/${page}${query}`);
    }
  });
}
function applyOverlayMouse(ignore) {
  if (!overlayWin) return;
  overlayWin.setIgnoreMouseEvents(ignore, { forward: true });
  overlayInteractive = !ignore;
}
function createPanelWindow() {
  const bounds = panelWindowBounds();
  const win = new import_electron.BrowserWindow({
    ...bounds,
    minWidth: Math.min(960, bounds.width),
    minHeight: Math.min(620, bounds.height),
    show: false,
    backgroundColor: "#0b0d14",
    title: "Charmy",
    autoHideMenuBar: true,
    icon: import_node_path.default.join(__dirname, "..", "build", "icon.png"),
    webPreferences: {
      preload: import_node_path.default.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false
    }
  });
  win.on("close", (event) => {
    if (!isQuitting) {
      event.preventDefault();
      win.hide();
    }
  });
  win.once("ready-to-show", () => {
    win.show();
  });
  windowLoads.panel = loadPage(win, "index.html");
  return win;
}
function createOverlayWindow() {
  const pos = loadPosition() ?? defaultOverlayBounds();
  const win = new import_electron.BrowserWindow({
    width: OVERLAY_W,
    height: OVERLAY_H,
    x: pos.x,
    y: pos.y,
    transparent: true,
    backgroundColor: "#00000000",
    frame: false,
    hasShadow: false,
    resizable: false,
    movable: true,
    minimizable: false,
    maximizable: false,
    fullscreenable: false,
    skipTaskbar: true,
    focusable: false,
    show: false,
    acceptFirstMouse: true,
    title: "Charmy overlay",
    icon: import_node_path.default.join(__dirname, "..", "build", "icon.png"),
    webPreferences: {
      preload: import_node_path.default.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
      backgroundThrottling: false
    }
  });
  win.setAlwaysOnTop(true, "screen-saver");
  win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  win.setIgnoreMouseEvents(true, { forward: true });
  win.once("ready-to-show", () => {
    win.showInactive();
    win.setAlwaysOnTop(true, "screen-saver");
  });
  windowLoads.overlay = loadPage(win, "overlay.html");
  return win;
}
function showPanel() {
  if (!panelWin) return;
  if (panelWin.isMinimized()) panelWin.restore();
  panelWin.show();
  panelWin.focus();
}
function createTray() {
  const iconPath = import_node_path.default.join(__dirname, "..", "build", "icon.png");
  let image = import_electron.nativeImage.createFromPath(iconPath);
  if (image.isEmpty()) image = import_electron.nativeImage.createEmpty();
  tray = new import_electron.Tray(image.resize({ width: 22, height: 22 }));
  tray.setToolTip("Charmy \u2014 desktop companion");
  const rebuild = () => {
    const menu = import_electron.Menu.buildFromTemplate([
      { label: "Otw\xF3rz panel", click: () => showPanel() },
      {
        label: "Poka\u017C / ukryj companionk\u0119",
        click: () => {
          if (!overlayWin) return;
          if (overlayWin.isVisible()) overlayWin.hide();
          else overlayWin.showInactive();
        }
      },
      { type: "separator" },
      {
        label: "DND na 30 minut",
        click: () => {
          void automationSendDirect("autonomy.dnd", { minutes: 30 });
        }
      },
      { label: "Zako\u0144cz Charmy", click: () => import_electron.app.quit() }
    ]);
    tray?.setContextMenu(menu);
  };
  rebuild();
  tray.on("click", () => showPanel());
}
var isQuitting = false;
function execFileText(cmd, args, timeout = 1200) {
  return new Promise((resolve) => {
    (0, import_node_child_process.execFile)(cmd, args, { timeout }, (err, stdout) => {
      if (err) resolve(null);
      else resolve(String(stdout));
    });
  });
}
async function getContext() {
  let idleSeconds = 0;
  try {
    idleSeconds = import_electron.powerMonitor.getSystemIdleTime();
  } catch {
  }
  let activeApp = null;
  let activeTitle = null;
  try {
    const id = (await execFileText("xdotool", ["getactivewindow"]))?.trim();
    if (id) {
      const title = await execFileText("xdotool", ["getwindowname", id]);
      activeTitle = title ? title.trim().slice(0, 160) : null;
      const cls = await execFileText("xprop", ["-id", id, "WM_CLASS"]);
      const matches = cls ? [...cls.matchAll(/"([^"]*)"/g)].map((m) => m[1]) : [];
      activeApp = matches.length ? matches[matches.length - 1].toLowerCase() : null;
    }
  } catch {
  }
  return { idleSeconds, activeApp, activeTitle, music: null };
}
var KEY_MAP = {
  F1: "F1",
  F2: "F2",
  F3: "F3",
  F4: "F4",
  F5: "F5",
  F6: "F6",
  F7: "F7",
  F8: "F8",
  F9: "F9",
  F10: "F10",
  F11: "F11",
  F12: "F12",
  RightCtrl: "CtrlRight",
  Space: "Space",
  CapsLock: "CapsLock",
  AltRight: "AltRight",
  ShiftRight: "ShiftRight"
};
var pttHotkey = "F9";
var pttKeycode = null;
var pttDown = false;
var uiohookStarted = false;
var fallbackRegistered = false;
function sendPtt(phase) {
  overlayWin?.webContents.send("charmy:ptt", phase);
}
function setupUiohook() {
  if (uiohookStarted) return true;
  try {
    const uio = require("uiohook-napi");
    globalThis.__charmyUio = uio;
    uio.uIOhook.on("keydown", (e) => {
      if (pttKeycode !== null && e.keycode === pttKeycode && !pttDown) {
        pttDown = true;
        sendPtt("down");
      }
    });
    uio.uIOhook.on("keyup", (e) => {
      if (pttKeycode !== null && e.keycode === pttKeycode && pttDown) {
        pttDown = false;
        sendPtt("up");
      }
    });
    uio.uIOhook.start();
    uiohookStarted = true;
    log("uiohook started");
    return true;
  } catch (err) {
    log("uiohook unavailable, falling back to globalShortcut toggle:", String(err));
    return false;
  }
}
function registerPtt(hotkey) {
  const normalized = KEY_MAP[hotkey] ? hotkey : "F9";
  const keyName = KEY_MAP[normalized];
  if (fallbackRegistered) {
    import_electron.globalShortcut.unregisterAll();
    fallbackRegistered = false;
  }
  if (uiohookStarted) {
    const uio = globalThis.__charmyUio;
    pttHotkey = normalized;
    pttKeycode = uio ? uio.UiohookKey[keyName] ?? null : null;
    log("PTT set to", normalized, "keycode", pttKeycode);
    return;
  }
  pttHotkey = normalized;
  pttKeycode = null;
  try {
    const accel = normalized === "RightCtrl" ? "Control" : normalized;
    import_electron.globalShortcut.register(accel, () => {
      pttDown = !pttDown;
      sendPtt(pttDown ? "down" : "up");
    });
    fallbackRegistered = true;
  } catch (err) {
    log("could not register fallback shortcut", String(err));
  }
}
function registerIpc() {
  import_electron.ipcMain.handle("runtime:get", async () => {
    const rt = await runtimeAlive();
    return rt;
  });
  import_electron.ipcMain.handle("context:get", async () => getContext());
  import_electron.ipcMain.handle("autostart:get", async () => getAutostartInfo());
  import_electron.ipcMain.handle("autostart:set", async (_e, enabled) => {
    const file = autostartFilePath();
    try {
      if (enabled) {
        import_node_fs.default.mkdirSync(import_node_path.default.dirname(file), { recursive: true });
        import_node_fs.default.writeFileSync(file, autostartDesktopEntry(), { encoding: "utf-8", mode: 420 });
      } else {
        import_node_fs.default.rmSync(file, { force: true });
      }
      const info = getAutostartInfo();
      log(`autostart ${info.enabled ? "enabled" : "disabled"}: ${file}`);
      return { ok: true, ...info };
    } catch (err) {
      log("autostart update failed", String(err));
      return { ok: false, detail: String(err), ...getAutostartInfo() };
    }
  });
  import_electron.ipcMain.on("overlay:interactive", (_e, interactive) => {
    if (process.env.CHARMY_SHOT_DIR && process.env.CHARMY_SHOT_INTERACTIVE !== "1") return;
    if (!overlayWin) return;
    if (overlayInteractive === interactive) return;
    applyOverlayMouse(!interactive);
  });
  import_electron.ipcMain.on("overlay:drag", (_e, offsetX, offsetY) => {
    if (!overlayWin) return;
    if (!overlayDragOrigin) overlayDragOrigin = overlayWin.getBounds();
    const ox = Number.isFinite(offsetX) ? offsetX : 0;
    const oy = Number.isFinite(offsetY) ? offsetY : 0;
    const x = Math.round(overlayDragOrigin.x + ox);
    const y = Math.round(overlayDragOrigin.y + oy);
    overlayDragTarget = { x, y };
    const current = overlayWin.getBounds();
    if (current.x === x && current.y === y) return;
    overlayWin.setBounds(
      { x, y, width: overlayDragOrigin.width, height: overlayDragOrigin.height },
      false
    );
  });
  import_electron.ipcMain.on("overlay:drag-end", () => {
    const origin = overlayDragOrigin;
    const target = overlayDragTarget;
    overlayDragOrigin = null;
    overlayDragTarget = null;
    if (overlayWin && origin && target) {
      const clamped = clampOverlayToDisplay(target.x, target.y);
      const b = overlayWin.getBounds();
      if (clamped.x !== b.x || clamped.y !== b.y) {
        overlayWin.setBounds({ ...b, ...clamped }, false);
      }
      writePosition(clamped.x, clamped.y);
      return;
    }
    savePosition();
  });
  import_electron.ipcMain.on("overlay:focus-mode", (_e, enabled) => {
    if (!overlayWin) return;
    overlayWin.setFocusable(enabled);
    if (enabled) {
      overlayWin.focus();
    } else {
      overlayWin.blur();
    }
  });
  import_electron.ipcMain.on("ptt:register", (_e, hotkey) => registerPtt(hotkey));
  import_electron.ipcMain.on("panel:open", () => showPanel());
  import_electron.ipcMain.on("panel:hide", () => panelWin?.hide());
  import_electron.ipcMain.on("external:open", (_e, url) => {
    if (typeof url === "string" && /^https?:\/\//.test(url)) void import_electron.shell.openExternal(url);
  });
  import_electron.ipcMain.on("app:log", (_e, msg) => log("[renderer]", String(msg).slice(0, 500)));
  import_electron.ipcMain.on("window:ready", (_e, channel) => log("renderer ready:", channel));
  import_electron.ipcMain.on("overlay:save-position", () => savePosition());
  import_electron.ipcMain.on("ptt:debug-save", (_e, b64) => {
    if (process.env.CHARMY_PTT_DEBUG !== "1") return;
    try {
      import_node_fs.default.writeFileSync(import_node_path.default.join(LOGS_DIR, "ptt-debug.wav"), Buffer.from(String(b64), "base64"));
    } catch {
    }
  });
}
async function automationSendDirect(type, payload) {
  const rt = await runtimeAlive();
  if (!rt) return;
  const ws = new import_websocket.default(`ws://127.0.0.1:${rt.port}/ws`);
  ws.on("open", () => {
    ws.send(JSON.stringify({ type: "hello", payload: { token: rt.token } }));
    setTimeout(() => {
      ws.send(JSON.stringify({ type, payload }));
      setTimeout(() => ws.close(), 300);
    }, 200);
  });
  ws.on("error", () => ws.close());
}
var cursorTimer = null;
var cursorIntervalMs = 50;
function startCursorPolling() {
  if (cursorTimer) return;
  cursorTimer = setInterval(() => {
    if (!overlayWin || overlayWin.isDestroyed() || !overlayWin.isVisible()) return;
    try {
      if (process.env.CHARMY_SHOT_DIR && process.env.CHARMY_SHOT_INTERACTIVE !== "1") {
        overlayWin.webContents.send("overlay:cursor", { x: -1, y: -1, inside: false });
        return;
      }
      const pt = import_electron.screen.getCursorScreenPoint();
      const b = overlayWin.getBounds();
      const x = pt.x - b.x;
      const y = pt.y - b.y;
      overlayWin.webContents.send("overlay:cursor", {
        x,
        y,
        inside: x >= 0 && y >= 0 && x <= b.width && y <= b.height
      });
    } catch {
    }
  }, cursorIntervalMs);
}
var AutoCoreClient = class {
  constructor(rt) {
    this.rt = rt;
  }
  rt;
  ws = null;
  snapshot = null;
  events = [];
  waiters = [];
  async connect() {
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error("ws connect timeout")), 5e3);
      const ws = new import_websocket.default(`ws://127.0.0.1:${this.rt.port}/ws`);
      this.ws = ws;
      ws.on("open", () => {
        ws.send(JSON.stringify({ type: "hello", payload: { token: this.rt.token } }));
      });
      ws.on("message", (data) => {
        let ev;
        try {
          ev = JSON.parse(String(data));
        } catch {
          return;
        }
        if (ev.type === "init") {
          this.snapshot = ev.payload.snapshot;
          clearTimeout(timer);
          resolve();
        }
        if (ev.type === "snapshot") this.snapshot = ev.payload;
        ev._at = Date.now();
        this.events.push(ev);
        if (this.events.length > 400) this.events.shift();
        for (const w of [...this.waiters]) {
          if (w.pred(ev)) {
            clearTimeout(w.timer);
            this.waiters = this.waiters.filter((x) => x !== w);
            w.resolve(ev);
          }
        }
      });
      ws.on("error", (err) => {
        clearTimeout(timer);
        reject(err);
      });
    });
  }
  send(type, payload = {}) {
    this.ws?.send(JSON.stringify({ type, payload }));
  }
  waitFor(label, pred, timeoutMs = 3e4, fromIndex = 0) {
    for (let i = fromIndex; i < this.events.length; i++) {
      if (pred(this.events[i])) return Promise.resolve(this.events[i]);
    }
    return new Promise((resolve) => {
      const timer = setTimeout(() => {
        this.waiters = this.waiters.filter((w) => w !== entry);
        log(`[auto] timeout waiting for ${label}`);
        resolve(null);
      }, timeoutMs);
      const entry = {
        pred,
        resolve: (ev) => resolve(ev),
        timer,
        label
      };
      this.waiters.push(entry);
    });
  }
  close() {
    try {
      this.ws?.close();
    } catch {
    }
  }
};
function approxWavDurationMs(ev) {
  try {
    const b64 = ev?.payload?.dataBase64;
    if (typeof b64 !== "string" || b64.length < 100) return null;
    const bytes = Math.floor(b64.length * 3 / 4) - 44;
    if (bytes <= 0) return null;
    if (ev?.payload?.sampleRate) return bytes / (Number(ev.payload.sampleRate) * 2) * 1e3;
    return bytes / (24e3 * 2) * 1e3;
  } catch {
    return null;
  }
}
function isLineAudioStart(ev, lineId) {
  return (ev?.type === "audio.line" || ev?.type === "audio.none" || ev?.type === "audio.stream.chunk") && ev.payload?.lineId === lineId;
}
function bubbleWaitMs(ev) {
  if (ev?.type !== "audio.line") return 1100;
  const d = approxWavDurationMs(ev);
  if (!d) return 1800;
  return Math.max(1e3, Math.min(5e3, d * 0.93));
}
async function captureWindow(win, dir, name) {
  if (!win || win.isDestroyed()) return null;
  try {
    const image = await win.webContents.capturePage();
    const file = import_node_path.default.join(dir, name);
    import_node_fs.default.writeFileSync(file, image.toPNG());
    log("[auto] captured", file);
    return file;
  } catch (err) {
    log("[auto] capture failed", name, String(err));
    return null;
  }
}
function xdo(args) {
  return new Promise((resolve) => {
    (0, import_node_child_process.execFile)("xdotool", args, { timeout: 2500 }, (err, stdout) => resolve(err ? null : String(stdout)));
  });
}
async function ensureKanaGreeted(client) {
  const companions = client.snapshot?.companions || [];
  const kana = companions.find((c) => c.id === "kana") || companions[0];
  if (!kana) return null;
  if (client.snapshot?.activeCompanionId !== kana.id) {
    const idx = client.events.length;
    client.send("companion.activate", { companionId: kana.id });
    await client.waitFor("activate kana", (ev) => ev.type === "snapshot" && ev.payload?.activeCompanionId === kana.id, 15e3, idx);
  }
  const greetLine = await client.waitFor(
    "kana greeting line",
    (ev) => ev.type === "utterance.line" && ev.payload?.companionId === kana.id && String(ev.payload?.turnId || "").startsWith("greet"),
    7e3,
    0
  );
  if (greetLine) {
    await client.waitFor(
      "kana greeting end",
      (ev) => ev.type === "utterance.end" && ev.payload?.turnId === greetLine.payload.turnId,
      12e4,
      0
    );
    const greetAudio = client.events.find(
      (ev) => ev.type === "audio.line" && ev.payload?.lineId === greetLine.payload.lineId
    );
    let waitMs = 2600;
    if (greetAudio && typeof greetAudio._at === "number") {
      const durMs = approxWavDurationMs(greetAudio) ?? 2600;
      waitMs = Math.max(2600, durMs + 700 - (Date.now() - greetAudio._at));
    }
    log(`[auto] greeting playback wait: ${Math.round(waitMs)} ms`);
    await sleep(waitMs);
  } else {
    await sleep(2500);
  }
  return kana;
}
async function waitForReactionAndCapture(client, dir, fromIdx, fileName) {
  const line = await client.waitFor(
    "reaction line",
    (ev) => ev.type === "utterance.line" && String(ev.payload?.turnId || "").startsWith("react"),
    3e4,
    fromIdx
  );
  if (!line) return null;
  const turnId = String(line.payload.turnId);
  const audio = await client.waitFor(
    "reaction audio",
    (ev) => isLineAudioStart(ev, line.payload.lineId),
    9e4,
    fromIdx
  );
  await sleep(bubbleWaitMs(audio));
  await captureWindow(overlayWin, dir, fileName);
  await client.waitFor("reaction end", (ev) => ev.type === "utterance.end" && ev.payload?.turnId === turnId, 9e4, fromIdx);
  await sleep(2500);
  return turnId;
}
async function runInteractionScenario(client, dir) {
  log("[auto] scenario: interact");
  const kana = await ensureKanaGreeted(client);
  if (!kana || !overlayWin) return;
  let idx = client.events.length;
  let b = overlayWin.getBounds();
  await xdo(["mousemove", String(b.x + 280), String(b.y + 200)]);
  await sleep(450);
  await xdo(["click", "1"]);
  log("[auto] poke result turn:", await waitForReactionAndCapture(client, dir, idx, "M1-10-overlay-kana-poke.png"));
  idx = client.events.length;
  b = overlayWin.getBounds();
  const before = { x: b.x, y: b.y };
  const sx = b.x + 280;
  const sy = b.y + 430;
  await xdo(["mousemove", String(sx), String(sy)]);
  await sleep(450);
  await xdo(["mousedown", "1"]);
  for (let i = 1; i <= 6; i++) {
    await xdo(["mousemove", String(sx - i * 10), String(sy - i * 3)]);
    await sleep(55);
  }
  await xdo(["mouseup", "1"]);
  await sleep(350);
  b = overlayWin.getBounds();
  log("[auto] drag moved overlay by", b.x - before.x, b.y - before.y);
  log("[auto] drag result turn:", await waitForReactionAndCapture(client, dir, idx, "M1-11-overlay-kana-drag.png"));
  idx = client.events.length;
  for (let i = 0; i < 3; i++) {
    b = overlayWin.getBounds();
    await xdo(["mousemove", String(b.x + 280), String(b.y + 125)]);
    await sleep(i === 0 ? 450 : 130);
    await xdo(["click", "1"]);
    await sleep(130);
  }
  const firstLine = await client.waitFor(
    "pat burst first line",
    (ev) => ev.type === "utterance.line" && String(ev.payload?.turnId || "").startsWith("react"),
    2e4,
    idx
  );
  let targetLine = firstLine;
  if (firstLine) {
    const firstTurn = firstLine.payload.turnId;
    const secondLine = await client.waitFor(
      "pat line replacing poke",
      (ev) => ev.type === "utterance.line" && String(ev.payload?.turnId || "").startsWith("react") && ev.payload?.turnId !== firstTurn,
      2500,
      idx
    );
    if (secondLine) targetLine = secondLine;
    log("[auto] pat burst turns:", firstTurn, "->", targetLine?.payload?.turnId);
  }
  if (targetLine) {
    const turnId = targetLine.payload.turnId;
    const audio = await client.waitFor(
      "pat audio",
      (ev) => isLineAudioStart(ev, targetLine.payload.lineId),
      9e4,
      idx
    );
    await sleep(bubbleWaitMs(audio));
    await captureWindow(overlayWin, dir, "M1-12-overlay-kana-pat.png");
    await client.waitFor("pat end", (ev) => ev.type === "utterance.end" && ev.payload?.turnId === turnId, 9e4, idx);
    await sleep(2500);
  } else {
    log("[auto] pat burst produced no reaction line");
  }
  b = overlayWin.getBounds();
  await xdo(["mousemove", String(b.x + 24), String(b.y + 24)]);
  await sleep(500);
  await captureWindow(panelWin, dir, "M1-13-panel-after-interactions.png");
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "events.json"), JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2));
}
async function captureAutonomyBubble(client, dir, fromIdx, fileName) {
  const line = await client.waitFor(
    "autonomy line",
    (ev) => ev.type === "utterance.line" && String(ev.payload?.turnId || "").startsWith("auto"),
    2e4,
    fromIdx
  );
  if (!line) return false;
  const audio = await client.waitFor(
    "autonomy audio",
    (ev) => isLineAudioStart(ev, line.payload.lineId),
    12e4,
    fromIdx
  );
  await sleep(bubbleWaitMs(audio));
  await captureWindow(overlayWin, dir, fileName);
  await client.waitFor("autonomy end", (ev) => ev.type === "utterance.end" && ev.payload?.turnId === line.payload.turnId, 12e4, fromIdx);
  await sleep(2600);
  return true;
}
async function runPttScenario(client, dir) {
  log("[auto] scenario: ptt");
  const kana = await ensureKanaGreeted(client);
  if (!kana || !overlayWin) return;
  let idx = client.events.length;
  let b = overlayWin.getBounds();
  await xdo(["mousemove", String(b.x + 280), String(b.y + 430)]);
  await sleep(400);
  await xdo(["keydown", "F9"]);
  await sleep(3600);
  await xdo(["keyup", "F9"]);
  let transcript = await client.waitFor("transcript (hotkey F9)", (ev) => ev.type === "transcript", 1e4, idx);
  log("[auto] ptt hotkey F9 transcript:", transcript ? transcript.payload.text : "none");
  if (!transcript) {
    idx = client.events.length;
    b = overlayWin.getBounds();
    await xdo(["mousemove", String(b.x + 280), String(b.y + 430)]);
    await sleep(450);
    await xdo(["mousemove", String(b.x + 280), String(b.y + 719)]);
    await sleep(350);
    await xdo(["mousedown", "1"]);
    await sleep(3600);
    await xdo(["mouseup", "1"]);
    transcript = await client.waitFor("transcript (toolbar button)", (ev) => ev.type === "transcript", 12e3, idx);
    log("[auto] ptt toolbar-button transcript:", transcript ? transcript.payload.text : "none");
  }
  if (transcript) {
    log("[auto] ptt transcript lang:", transcript.payload.lang, "text:", transcript.payload.text);
    const line = await client.waitFor(
      "ptt reply line",
      (ev) => ev.type === "utterance.line" && ev.payload?.companionId === kana.id && !String(ev.payload?.turnId || "").startsWith("greet"),
      9e4,
      idx
    );
    if (line) {
      const audio = await client.waitFor(
        "ptt reply audio",
        (ev) => isLineAudioStart(ev, line.payload.lineId),
        9e4,
        idx
      );
      await sleep(bubbleWaitMs(audio));
      await captureWindow(overlayWin, dir, "M1-14-overlay-kana-ptt.png");
      await client.waitFor("ptt reply end", (ev) => ev.type === "utterance.end" && ev.payload?.turnId === line.payload.turnId, 9e4, idx);
      await sleep(2500);
    }
  }
  b = overlayWin.getBounds();
  await xdo(["mousemove", String(b.x + 20), String(b.y + 20)]);
  await sleep(400);
  import_node_fs.default.writeFileSync(
    import_node_path.default.join(dir, "ptt_events.json"),
    JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2)
  );
}
async function runAutonomyScenario(client, dir) {
  log("[auto] scenario: autonomy");
  const kana = await ensureKanaGreeted(client);
  if (!kana) return;
  client.send("settings.update", {
    scope: "companion",
    companionId: kana.id,
    patch: {
      autonomy: {
        level: "active",
        triggers: ["startup", "return", "idle", "late_night", "active_app", "open_loop"],
        apps: ["obsidian"]
      }
    }
  });
  await sleep(700);
  const decisions = [];
  let captured = false;
  const keepContext = (payload) => {
    client.send("context.update", payload);
    const timer = setInterval(() => client.send("context.update", payload), 250);
    return () => clearInterval(timer);
  };
  const logDecision = (ev) => {
    decisions.push(`${ev.payload?.trigger}:${ev.payload?.speak}:${ev.payload?.reason}`);
    log("[auto] autonomy decision", ev.payload?.trigger, String(ev.payload?.speak), String(ev.payload?.reason || ""));
  };
  let idx = client.events.length;
  client.send("context.update", { idleSeconds: 2e3, activeApp: "unknown", activeTitle: "test", music: null });
  await sleep(500);
  client.send("context.update", { idleSeconds: 0, activeApp: "unknown", activeTitle: "test", music: null });
  const decReturn = await client.waitFor("decision return", (ev) => ev.type === "autonomy.decision" && ev.payload?.trigger === "return", 45e3, idx);
  if (decReturn) {
    logDecision(decReturn);
    if (decReturn.payload?.speak) captured = await captureAutonomyBubble(client, dir, idx, "M1-10-overlay-kana-autonomy.png") || captured;
  }
  idx = client.events.length;
  const stopAppContext = keepContext({ idleSeconds: 0, activeApp: "obsidian", activeTitle: "Notatki", music: null });
  const decApp = await client.waitFor("decision active_app", (ev) => ev.type === "autonomy.decision" && ev.payload?.trigger === "active_app", 45e3, idx);
  stopAppContext();
  if (decApp) {
    logDecision(decApp);
    if (decApp.payload?.speak) captured = await captureAutonomyBubble(client, dir, idx, "M1-10-overlay-kana-autonomy.png") || captured;
  }
  if (!captured) {
    idx = client.events.length;
    const stopIdleContext = keepContext({ idleSeconds: 1e3, activeApp: "unknown", activeTitle: "test", music: null });
    const decIdle = await client.waitFor("decision idle", (ev) => ev.type === "autonomy.decision" && ev.payload?.trigger === "idle", 3e4, idx);
    stopIdleContext();
    if (decIdle) {
      logDecision(decIdle);
      if (decIdle.payload?.speak) captured = await captureAutonomyBubble(client, dir, idx, "M1-10-overlay-kana-autonomy.png") || captured;
    }
  }
  await captureWindow(panelWin, dir, "M1-11-panel-autonomy.png");
  client.send("settings.update", {
    scope: "companion",
    companionId: kana.id,
    patch: { autonomy: { level: "gentle", triggers: ["startup", "return", "idle", "late_night", "active_app"], apps: [] } }
  });
  await sleep(400);
  import_node_fs.default.writeFileSync(
    import_node_path.default.join(dir, "autonomy_summary.json"),
    JSON.stringify({ captured, decisions, events: client.events.map((ev) => ({ type: ev.type, payload: ev.payload })) }, null, 2)
  );
  log("[auto] autonomy scenario done; decisions:", decisions.join(" | "));
}
async function runStreamScenario(client, dir) {
  log("[auto] scenario: stream");
  const findKana = () => (client.snapshot?.companions || []).find((c) => c.id === "kana");
  const kanaSnap = findKana();
  if (!kanaSnap) {
    log("[auto] stream: no kana companion");
    return;
  }
  client.send("settings.update", {
    scope: "companion",
    companionId: "kana",
    patch: {
      llm: { provider: "mock", model: "mock-1" },
      voice: { ...kanaSnap.voice, engine: "voxcpm2" }
    }
  });
  const applied = await client.waitFor(
    "kana streaming settings",
    (ev) => {
      if (ev.type !== "snapshot") return false;
      const k = (ev.payload?.companions || []).find((c) => c.id === "kana");
      return k?.voice?.engine === "voxcpm2" && k?.llm?.provider === "mock";
    },
    15e3,
    client.events.length
  );
  if (!applied) {
    log("[auto] stream: kana settings not applied");
    return;
  }
  await sleep(600);
  const kana = await ensureKanaGreeted(client);
  if (!kana || !overlayWin) return;
  const results = [];
  for (let round = 0; round < 2; round++) {
    const idx = client.events.length;
    const sentAt = Date.now();
    client.send("user.text", { text: "Streaming test: say something short." });
    const firstLine = await client.waitFor(
      "stream first line",
      (ev) => ev.type === "utterance.line" && ev.payload?.companionId === "kana" && !String(ev.payload?.turnId || "").startsWith("greet") && !String(ev.payload?.turnId || "").startsWith("react"),
      6e4,
      idx
    );
    if (!firstLine) {
      log("[auto] stream: no utterance.line");
      break;
    }
    const lineAt = firstLine._at ?? Date.now();
    const turnId = String(firstLine.payload.turnId);
    const lineId = String(firstLine.payload.lineId);
    const firstChunk = await client.waitFor(
      "stream first chunk",
      (ev) => ev.type === "audio.stream.chunk" && ev.payload?.lineId === lineId,
      12e4,
      idx
    );
    const chunkAt = firstChunk?._at ?? Date.now();
    await sleep(800);
    const capturedAt = Date.now();
    await captureWindow(overlayWin, dir, round === 0 ? "stream-1-overlay.png" : "stream-2-overlay-cache.png");
    const streamEnd = await client.waitFor(
      "stream line end",
      (ev) => ev.type === "audio.stream.end" && ev.payload?.lineId === lineId,
      12e4,
      idx
    );
    const streamEndAt = streamEnd?._at ?? Date.now();
    await client.waitFor("stream turn end", (ev) => ev.type === "utterance.end" && ev.payload?.turnId === turnId, 12e4, idx);
    await sleep(300);
    await captureWindow(panelWin, dir, round === 0 ? "stream-1-panel.png" : "stream-2-panel-cache.png");
    const evs = client.events.slice(idx);
    results.push({
      round,
      turnId,
      lineAtMs: lineAt - sentAt,
      firstChunkAtMs: firstChunk ? chunkAt - sentAt : null,
      ttsFirstChunkAfterLineMs: firstChunk ? chunkAt - lineAt : null,
      streamEndAtMs: streamEnd ? streamEndAt - sentAt : null,
      capturedMsAfterFirstChunk: capturedAt - (chunkAt || sentAt),
      chunks: evs.filter((e) => e.type === "audio.stream.chunk").length,
      starts: evs.filter((e) => e.type === "audio.stream.start").length,
      ends: evs.filter((e) => e.type === "audio.stream.end").map((e) => ({ cached: e.payload?.cached, chunks: e.payload?.chunks, audioSeconds: e.payload?.audioSeconds })),
      legacyAudioLines: evs.filter((e) => e.type === "audio.line").length,
      capturedWhileStreaming: streamEnd ? capturedAt < streamEndAt : null
    });
    log(`[auto] stream round ${round}:`, JSON.stringify(results[results.length - 1]));
    await sleep(2400);
  }
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "stream_summary.json"), JSON.stringify(results, null, 2));
  import_node_fs.default.writeFileSync(
    import_node_path.default.join(dir, "events.json"),
    JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2)
  );
}
async function runDiagnosticsScenario(client, dir) {
  log("[auto] scenario: diagnostics");
  client.send("settings.update", {
    scope: "companion",
    companionId: "kana",
    patch: { llm: { provider: "mock", model: "mock-1" } }
  });
  await sleep(700);
  const kana = await ensureKanaGreeted(client);
  if (!kana || !panelWin) return;
  let idx = client.events.length;
  client.send("user.text", { text: "A tak w og\xF3le, mam na imi\u0119 \u0141ukasz i lubi\u0119 herbat\u0119." });
  const line = await client.waitFor(
    "diagnostics seed line",
    (ev) => ev.type === "utterance.line" && ev.payload?.companionId === kana.id && !String(ev.payload?.turnId || "").startsWith("greet") && !String(ev.payload?.turnId || "").startsWith("react"),
    6e4,
    idx
  );
  if (line) {
    await client.waitFor("diagnostics seed end", (ev) => ev.type === "utterance.end" && ev.payload?.turnId === line.payload.turnId, 6e4, idx);
    await sleep(1800);
  }
  panelWin.webContents.send("charmy:automation", { action: "ui.global", tab: "diagnostics" });
  await sleep(1500);
  await captureWindow(panelWin, dir, "diag-1-initial.png");
  const modalText = async () => String(
    await panelWin.webContents.executeJavaScript(
      `(() => { const m = document.querySelector('.modal-body'); return m ? m.innerText : ''; })()`,
      true
    )
  );
  const clickButton = async (label, exact = false) => {
    const clicked = await panelWin.webContents.executeJavaScript(
      `(() => {
        const norm = (s) => (s || '').replace(/\\s+/g, ' ').trim();
        const b = Array.from(document.querySelectorAll('button')).find((x) =>
          ${exact ? `norm(x.textContent) === ${JSON.stringify(label)}` : `norm(x.textContent).includes(${JSON.stringify(label)})`} && !x.disabled);
        if (b) { b.click(); return true; }
        return false;
      })()`,
      true
    );
    log(`[auto] diagnostics click ${label}: ${clicked}`);
    return Boolean(clicked);
  };
  await clickButton("Backup pami\u0119ci");
  await sleep(1200);
  await clickButton("Eksportuj logi");
  await sleep(1600);
  await captureWindow(panelWin, dir, "diag-2-after-backup-export.png");
  const textAfterExport = await modalText();
  const clickedImport = await clickButton("Importuj", true);
  await sleep(350);
  const clickedConfirm = clickedImport ? await clickButton("Potwierd\u017A import", false) : false;
  await sleep(1600);
  await panelWin.webContents.executeJavaScript(
    `(() => { const m = document.querySelector('.modal-body'); if (m) m.scrollTop = m.scrollHeight; })()`,
    true
  );
  await sleep(400);
  await captureWindow(panelWin, dir, "diag-3-after-import-scrolled.png");
  const text = await modalText();
  const lower = text.toLowerCase();
  const redactionMatch = textAfterExport.match(/redakcje: (\d+)/);
  const exported = import_node_fs.default.existsSync(import_node_path.default.join(DATA_DIR, "exports")) ? import_node_fs.default.readdirSync(import_node_path.default.join(DATA_DIR, "exports")).filter((f) => f.endsWith(".zip")) : [];
  const backups = import_node_fs.default.existsSync(import_node_path.default.join(DATA_DIR, "backups")) ? import_node_fs.default.readdirSync(import_node_path.default.join(DATA_DIR, "backups")).filter((f) => f.endsWith(".json")) : [];
  const summary = {
    clickedImport,
    clickedConfirm,
    hasSystem: lower.includes("system") && text.includes("GPU"),
    hasStorage: lower.includes("dysk (data/)"),
    hasCompanions: text.includes("Arima Kana") && text.includes("Fakty (aktywne)"),
    hasExportedLogs: textAfterExport.includes("Zapisano data/exports/logs-"),
    exportRedactions: redactionMatch ? Number(redactionMatch[1]) : null,
    hasBackupFile: text.includes("memory-") && text.includes("fakty 2"),
    hasImportResult: text.includes("Zaimportowano pami\u0119\u0107"),
    exportedZips: exported,
    backupFiles: backups,
    modalText: text
  };
  log("[auto] diagnostics summary:", JSON.stringify({ ...summary, modalText: void 0 }));
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "diagnostics_summary.json"), JSON.stringify(summary, null, 2));
  import_node_fs.default.writeFileSync(
    import_node_path.default.join(dir, "events.json"),
    JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2)
  );
  panelWin.webContents.send("charmy:automation", { action: "ui.close" });
  await sleep(300);
}
async function setFileInputFiles(win, selector, files) {
  let attached = false;
  try {
    win.webContents.debugger.attach("1.3");
    attached = true;
  } catch {
  }
  try {
    await win.webContents.debugger.sendCommand("DOM.enable");
    const doc = await win.webContents.debugger.sendCommand("DOM.getDocument", { depth: -1 });
    const node = await win.webContents.debugger.sendCommand("DOM.querySelector", { nodeId: doc.root.nodeId, selector });
    if (!node?.nodeId) return false;
    await win.webContents.debugger.sendCommand("DOM.setFileInputFiles", { nodeId: node.nodeId, files });
    return true;
  } catch (err) {
    log("[auto] setFileInputFiles failed", String(err));
    return false;
  } finally {
    if (attached) {
      try {
        win.webContents.debugger.detach();
      } catch {
      }
    }
  }
}
async function runPacksScenario(client, dir) {
  log("[auto] scenario: packs");
  if (!panelWin) return;
  panelWin.webContents.send("charmy:automation", { action: "ui.global", tab: "packs" });
  await sleep(1300);
  await captureWindow(panelWin, dir, "packs-1-list.png");
  const modalText = async () => String(
    await panelWin.webContents.executeJavaScript(
      `(() => { const m = document.querySelector('.modal-body'); return m ? m.innerText : ''; })()`,
      true
    )
  );
  const clickButton = async (label, exact = false, withinSelector = "") => {
    const clicked = await panelWin.webContents.executeJavaScript(
      `(() => {
        const norm = (s) => (s || '').replace(/\\s+/g, ' ').trim();
        const root = ${withinSelector ? `document.querySelector(${JSON.stringify(withinSelector)}) || document` : "document"};
        const b = Array.from(root.querySelectorAll('button')).find((x) =>
          ${exact ? `norm(x.textContent) === ${JSON.stringify(label)}` : `norm(x.textContent).includes(${JSON.stringify(label)})`} && !x.disabled);
        if (b) { b.click(); return true; }
        return false;
      })()`,
      true
    );
    log(`[auto] packs click ${label}: ${clicked}`);
    return Boolean(clicked);
  };
  const text0 = await modalText();
  const exported = await clickButton("Eksportuj (ZIP)", false, ".pack-card");
  await sleep(1300);
  await captureWindow(panelWin, dir, "packs-2-after-export.png");
  const textAfterExport = await modalText();
  const exportDir = import_node_path.default.join(DATA_DIR, "exports", "packs");
  const zips = import_node_fs.default.existsSync(exportDir) ? import_node_fs.default.readdirSync(exportDir).filter((f) => f.endsWith(".zip")).sort() : [];
  const zipName = zips[zips.length - 1] || "";
  const zipPath = zipName ? import_node_path.default.join(exportDir, zipName) : "";
  let zipFiles = [];
  let zipYaml = "";
  if (zipPath && import_node_fs.default.existsSync(zipPath)) {
    try {
      const out = (0, import_node_child_process.execFileSync)(
        "python3",
        [
          "-c",
          'import sys,zipfile,json; z=zipfile.ZipFile(sys.argv[1]); print(json.dumps({"files": z.namelist(), "yaml": z.read("pack.yaml").decode("utf-8")}))',
          zipPath
        ],
        { encoding: "utf-8" }
      );
      const parsed = JSON.parse(out);
      zipFiles = Array.isArray(parsed.files) ? parsed.files : [];
      zipYaml = String(parsed.yaml || "");
    } catch (err) {
      log("[auto] zip inspect failed", String(err));
    }
  }
  const refValue = (yamlText, key) => {
    const m = yamlText.match(new RegExp(`^\\s*${key}:\\s*(.*)$`, "m"));
    if (!m) return null;
    const rawVal = m[1].trim().replace(/^["']|["']$/g, "");
    return rawVal === "" || rawVal === "null" || rawVal === "~" ? null : rawVal;
  };
  const fileSet = zipPath ? await setFileInputFiles(panelWin, "input[type=file]", [zipPath]) : false;
  await sleep(900);
  let text1 = await modalText();
  if (!text1.includes("Zainstaluj paczk\u0119")) {
    await panelWin.webContents.executeJavaScript(
      `(() => { const i = document.querySelector('input[type=file]'); if (i) i.dispatchEvent(new Event('change', { bubbles: true })); })()`,
      true
    );
    await sleep(1100);
    text1 = await modalText();
  }
  await panelWin.webContents.executeJavaScript(
    `(() => { const p = document.querySelector('.pack-preview'); if (p) p.scrollIntoView({ block: 'center' }); })()`,
    true
  );
  await sleep(500);
  await captureWindow(panelWin, dir, "packs-3-preview.png");
  const previewShown = text1.includes("Zainstaluj paczk\u0119") && text1.includes("Podgl\u0105d gotowy");
  const checkboxClicked = await panelWin.webContents.executeJavaScript(
    `(() => { const c = document.querySelector('.pack-overwrite input[type=checkbox]'); if (c) { c.click(); return true; } return false; })()`,
    true
  );
  await sleep(250);
  const installed = await clickButton("Zainstaluj paczk\u0119");
  await sleep(1500);
  await panelWin.webContents.executeJavaScript(
    `(() => { const m = document.querySelector('.modal-body'); if (m) m.scrollTop = 0; })()`,
    true
  );
  await sleep(400);
  await captureWindow(panelWin, dir, "packs-4-after-import.png");
  const text2 = await modalText();
  let packYamlAfter = "";
  try {
    packYamlAfter = import_node_fs.default.readFileSync(import_node_path.default.join(PACKS_DIR, "kana", "pack.yaml"), "utf-8");
  } catch (err) {
    log("[auto] read installed pack.yaml failed", String(err));
  }
  const afterRefAudio = refValue(packYamlAfter, "ref_audio");
  const afterRefText = refValue(packYamlAfter, "ref_text");
  const summary = {
    initialCards: (text0.match(/Eksportuj \(ZIP\)/g) || []).length,
    initialHasPrivateVoiceWarning: text0.includes("prywatny g\u0142os") && text0.includes("Prywatny g\u0142os (klon z klipu)"),
    exported,
    zipName,
    exportStatusShown: textAfterExport.includes("Zapisano data/exports/packs/") && textAfterExport.includes("usuni\u0119to prywatne refy g\u0142osu"),
    zipFiles,
    zipVoiceRefAudio: refValue(zipYaml, "ref_audio"),
    zipVoiceRefText: refValue(zipYaml, "ref_text"),
    fileSet,
    previewShown,
    previewHasOverwrite: text1.includes("Nadpisz istniej\u0105c\u0105 paczk\u0119"),
    previewHasStrippedWarning: text1.includes("Eksport usun\u0105\u0142 prywatne refy g\u0142osu"),
    previewHasExistingWarning: text1.includes("ju\u017C istnieje"),
    checkboxClicked,
    installed,
    importStatusShown: text2.includes("Zainstalowano paczk\u0119 kana") && text2.includes("nadpisano pliki paczki"),
    afterImportCards: (text2.match(/Eksportuj \(ZIP\)/g) || []).length,
    installedYamlRefAudio: afterRefAudio,
    installedYamlRefText: afterRefText,
    installedYamlHasPrivateRefs: Boolean(afterRefAudio || afterRefText),
    modalText: text2
  };
  log("[auto] packs summary:", JSON.stringify({ ...summary, modalText: void 0 }));
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "packs_summary.json"), JSON.stringify(summary, null, 2));
  import_node_fs.default.writeFileSync(
    import_node_path.default.join(dir, "events.json"),
    JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2)
  );
  panelWin.webContents.send("charmy:automation", { action: "ui.close" });
  await sleep(300);
}
async function runPersonaScenario(client, dir) {
  log("[auto] scenario: persona");
  if (!panelWin) return;
  client.send("settings.update", {
    scope: "companion",
    companionId: "kana",
    patch: { llm: { provider: "mock", model: "mock-1" } }
  });
  await sleep(700);
  panelWin.webContents.send("charmy:automation", { action: "ui.companion", companionId: "kana", tab: "persona" });
  const modalText = async () => String(
    await panelWin.webContents.executeJavaScript(
      `(() => { const m = document.querySelector('.modal-body'); return m ? m.innerText : ''; })()`,
      true
    )
  );
  const waitForText = async (needle, timeoutMs = 6e3) => {
    const deadline = Date.now() + timeoutMs;
    let text = await modalText();
    while (!text.includes(needle) && Date.now() < deadline) {
      await sleep(150);
      text = await modalText();
    }
    return text;
  };
  const text0 = await waitForText("Przywr\xF3\u0107 z paczki");
  await sleep(400);
  await captureWindow(panelWin, dir, "persona-1-editor.png");
  const clickButton = async (label, exact = false) => {
    const clicked = await panelWin.webContents.executeJavaScript(
      `(() => {
        const norm = (s) => (s || '').replace(/\\s+/g, ' ').trim();
        const b = Array.from(document.querySelectorAll('button')).find((x) =>
          ${exact ? `norm(x.textContent) === ${JSON.stringify(label)}` : `norm(x.textContent).includes(${JSON.stringify(label)})`} && !x.disabled);
        if (b) { b.click(); return true; }
        return false;
      })()`,
      true
    );
    log(`[auto] persona click ${label}: ${clicked}`);
    return Boolean(clicked);
  };
  const setNativeValue = async (selector, value) => {
    const ok = await panelWin.webContents.executeJavaScript(
      `(() => {
        const el = document.querySelector(${JSON.stringify(selector)});
        if (!el) return false;
        const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
        const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
        setter.call(el, ${JSON.stringify(value)});
        el.dispatchEvent(new Event('input', { bubbles: true }));
        return true;
      })()`,
      true
    );
    log(`[auto] persona set ${selector}: ${ok}`);
    return Boolean(ok);
  };
  const loaded = text0.includes("Przywr\xF3\u0107 z paczki") && /przykłady few-shot/i.test(text0);
  const examplesMatch0 = text0.match(/przykłady few-shot \((\d+) \/ (\d+)\)/i);
  const examplesBefore = examplesMatch0 ? Number(examplesMatch0[1]) : null;
  const personaValue = String(
    await panelWin.webContents.executeJavaScript(`(() => { const el = document.querySelector('[data-persona="personaText"]'); return el ? el.value : ''; })()`, true)
  );
  const personaMarker = "SEKCJA Z EDYTORA M3-02: w wolnych chwilach lubisz zielon\u0105 herbat\u0119 i czyta\u0107 scenariusze na g\u0142os.";
  await setNativeValue('[data-persona="personaText"]', `${personaValue}

${personaMarker}`);
  const taglineValue = String(
    await panelWin.webContents.executeJavaScript(`(() => { const el = document.querySelector('[data-persona="tagline"]'); return el ? el.value : ''; })()`, true)
  );
  await setNativeValue('[data-persona="tagline"]', `${taglineValue} (edytor)`);
  const firstUser = String(
    await panelWin.webContents.executeJavaScript(`(() => { const el = document.querySelector('[data-persona="example"] [data-persona="user"]'); return el ? el.value : ''; })()`, true)
  );
  await setNativeValue('[data-persona="example"] [data-persona="user"]', `${firstUser} (edytor)`);
  await sleep(400);
  await captureWindow(panelWin, dir, "persona-2-edited.png");
  await clickButton("Podgl\u0105d promptu");
  const textPreview = await waitForText("Podgl\u0105d promptu (system)");
  await sleep(250);
  const promptText = String(
    await panelWin.webContents.executeJavaScript(`(() => { const el = document.querySelector('[data-persona="prompt"]'); return el ? el.innerText : ''; })()`, true)
  );
  await panelWin.webContents.executeJavaScript(
    `(() => { const p = document.querySelector('.persona-preview'); if (p) p.scrollIntoView({ block: 'center' }); })()`,
    true
  );
  await sleep(500);
  await captureWindow(panelWin, dir, "persona-3-preview.png");
  await clickButton("Testuj prompt");
  const textTest = await waitForText("Test promptu");
  await sleep(300);
  await panelWin.webContents.executeJavaScript(
    `(() => { const p = document.querySelector('.persona-test-card'); if (p) p.scrollIntoView({ block: 'center' }); })()`,
    true
  );
  await sleep(500);
  await captureWindow(panelWin, dir, "persona-4-test.png");
  await clickButton("Zapisz person\u0119");
  const textSaved = await waitForText("Zapisano person\u0119");
  await sleep(600);
  await panelWin.webContents.executeJavaScript(
    `(() => { const m = document.querySelector('.modal-body'); if (m) m.scrollTop = 0; })()`,
    true
  );
  await sleep(400);
  await captureWindow(panelWin, dir, "persona-5-saved.png");
  await clickButton("Przywr\xF3\u0107 z paczki");
  await sleep(1100);
  const reloadedPersona = String(
    await panelWin.webContents.executeJavaScript(`(() => { const el = document.querySelector('[data-persona="personaText"]'); return el ? el.value : ''; })()`, true)
  );
  const reloadedUser = String(
    await panelWin.webContents.executeJavaScript(`(() => { const el = document.querySelector('[data-persona="example"] [data-persona="user"]'); return el ? el.value : ''; })()`, true)
  );
  let personaFile = "";
  let examplesText = "";
  let packYaml = "";
  let backupDirs = [];
  try {
    personaFile = import_node_fs.default.readFileSync(import_node_path.default.join(PACKS_DIR, "kana", "persona.md"), "utf-8");
    examplesText = import_node_fs.default.readFileSync(import_node_path.default.join(PACKS_DIR, "kana", "examples.jsonl"), "utf-8");
    packYaml = import_node_fs.default.readFileSync(import_node_path.default.join(PACKS_DIR, "kana", "pack.yaml"), "utf-8");
    const backupsRoot = import_node_path.default.join(DATA_DIR, "backups", "packs");
    backupDirs = import_node_fs.default.existsSync(backupsRoot) ? import_node_fs.default.readdirSync(backupsRoot).filter((f) => f.startsWith("kana-")) : [];
  } catch (err) {
    log("[auto] persona read-back failed", String(err));
  }
  const firstExample = examplesText.split("\n").find((l) => l.trim()) || "";
  const summary = {
    loaded,
    examplesBefore,
    addExampleDisabledAtLimit: await panelWin.webContents.executeJavaScript(
      `(() => { const b = document.querySelector('[data-persona="add-example"]'); return b ? b.disabled : null; })()`,
      true
    ),
    previewShown: textPreview.includes("Podgl\u0105d promptu (system)"),
    previewHasMarker: promptText.includes("SEKCJA Z EDYTORA M3-02"),
    previewHasEditedExample: promptText.includes("(edytor)"),
    previewStatsShown: /~\d+ tok\./.test(textPreview),
    testShown: textTest.includes("Test promptu") && textTest.includes("JSON OK"),
    testHasLines: textTest.includes("\u3075\u3046\u3093\u3001\u305D\u3046\u3044\u3046\u3053\u3068\u306D\u3002"),
    saveStatusShown: textSaved.includes("Zapisano person\u0119") && textSaved.includes("backups/packs/kana-"),
    filePersonaHasMarker: personaFile.includes("SEKCJA Z EDYTORA M3-02"),
    fileFirstExampleEdited: firstExample.includes("(edytor)") && firstExample.includes('"user"'),
    fileYamlTaglineEdited: packYaml.includes("(edytor)"),
    backupDirs,
    backupHasOriginal: backupDirs.length > 0,
    reloadedPersonaHasMarker: reloadedPersona.includes("SEKCJA Z EDYTORA M3-02"),
    reloadedUserEdited: reloadedUser.includes("(edytor)"),
    modalText: textSaved
  };
  log("[auto] persona summary:", JSON.stringify({ ...summary, modalText: void 0 }));
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "persona_summary.json"), JSON.stringify(summary, null, 2));
  import_node_fs.default.writeFileSync(
    import_node_path.default.join(dir, "events.json"),
    JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2)
  );
  panelWin.webContents.send("charmy:automation", { action: "ui.close" });
  await sleep(300);
}
async function runAvatarScenario(client, dir) {
  log("[auto] scenario: avatar");
  if (!panelWin) return;
  const js = async (code) => {
    try {
      return await panelWin.webContents.executeJavaScript(code, true);
    } catch (err) {
      log("[auto] avatar js error:", String(err), "||", code.replace(/\s+/g, " ").slice(0, 120));
      throw err;
    }
  };
  const modalText = async () => String(await js(`(() => { const m = document.querySelector('.modal-body'); return m ? m.innerText : ''; })()`));
  const waitForStatus = async (wantReady, timeoutMs = 45e3) => {
    const deadline2 = Date.now() + timeoutMs;
    while (Date.now() < deadline2) {
      const text = String(await js(`(() => { const el = document.querySelector('[data-avatar="status"]'); return el ? el.innerText : ''; })()`));
      if (wantReady ? text.includes("Podgl\u0105d gotowy") : text.includes("\u0141adowanie")) return;
      await sleep(250);
    }
    log(`[auto] avatar waitForStatus timeout (ready=${wantReady})`);
  };
  const clickSel = async (selector) => {
    const ok = await js(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (el && !el.disabled) { el.click(); return true; } return false; })()`);
    log(`[auto] avatar click ${selector}: ${ok}`);
    return Boolean(ok);
  };
  const scrollTo = async (selector) => {
    await js(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (el) el.scrollIntoView({ block: 'start' }); })()`);
    await sleep(500);
  };
  panelWin.webContents.send("charmy:automation", { action: "ui.companion", companionId: "kana", tab: "avatar" });
  await sleep(900);
  await waitForStatus(true);
  await sleep(700);
  await scrollTo(".modal-body");
  await js(`(() => { const m = document.querySelector('.modal-body'); if (m) m.scrollTop = 0; })()`);
  await sleep(300);
  await captureWindow(panelWin, dir, "avatar-1-live2d.png");
  const textL2d = await modalText();
  const statusL2d = String(await js(`(() => { const el = document.querySelector('[data-avatar="status"]'); return el ? el.innerText : ''; })()`));
  const paramsL2d = await js(`(() => document.querySelectorAll('[data-avatar="params"] .pack-chip').length)()`);
  const clickedEmotion = await clickSel('[data-avatar-emotion="teasing"]');
  await sleep(450);
  const clickedMotion = await clickSel('[data-avatar-motion="nod"]');
  await sleep(550);
  await captureWindow(panelWin, dir, "avatar-2-live2d-active.png");
  const activeL2d = String(await js(`(() => { const el = document.querySelector('[data-avatar="active"]'); return el ? el.innerText : ''; })()`));
  const targetsL2d = await js(`(() => Array.from(document.querySelectorAll('[data-avatar-target]')).map((el) => el.textContent))()`);
  await scrollTo('[data-avatar="emotions-table"]');
  await captureWindow(panelWin, dir, "avatar-3-mappings.png");
  const tablesInfo = await js(`(() => ({
    emotionsRows: document.querySelectorAll('[data-avatar="emotions-table"] tbody tr').length,
    motionsRows: document.querySelectorAll('[data-avatar="motions-table"] tbody tr').length,
    zonesRows: document.querySelectorAll('[data-avatar="zones-table"] tbody tr').length,
    hasLipSync: !!document.body.innerText.match(/Lip sync/i),
  }))()`);
  panelWin.webContents.send("charmy:automation", { action: "ui.companion", companionId: "shiori", tab: "avatar" });
  await sleep(1200);
  const deadline = Date.now() + 45e3;
  let vrmReady = false;
  while (Date.now() < deadline) {
    const text = await modalText();
    const st = String(await js(`(() => { const el = document.querySelector('[data-avatar="status"]'); return el ? el.innerText : ''; })()`));
    if (text.includes("VRM 3D \xB7 vrm-sample") && st.includes("Podgl\u0105d gotowy")) {
      vrmReady = true;
      break;
    }
    await sleep(300);
  }
  await sleep(700);
  await js(`(() => { const m = document.querySelector('.modal-body'); if (m) m.scrollTop = 0; })()`);
  await sleep(300);
  await captureWindow(panelWin, dir, "avatar-4-vrm.png");
  const textVrm = await modalText();
  const statusVrm = String(await js(`(() => { const el = document.querySelector('[data-avatar="status"]'); return el ? el.innerText : ''; })()`));
  const activeVrm = String(await js(`(() => { const el = document.querySelector('[data-avatar="active"]'); return el ? el.innerText : ''; })()`));
  const paramsVrm = await js(`(() => document.querySelectorAll('[data-avatar="params"] .pack-chip').length)()`);
  const clickedVrmEmotion = await clickSel('[data-avatar-emotion="happy"]');
  await sleep(600);
  const activeVrmHappy = String(await js(`(() => { const el = document.querySelector('[data-avatar="active"]'); return el ? el.innerText : ''; })()`));
  const summary = {
    statusL2d,
    loadedL2d: statusL2d.includes("Podgl\u0105d gotowy"),
    textHasLive2D: textL2d.includes("Live2D \xB7 haru"),
    paramsL2d,
    clickedEmotion,
    clickedMotion,
    activeL2d,
    targetsL2d,
    mappingTables: tablesInfo,
    vrmReady,
    statusVrm,
    textHasVrm: textVrm.includes("VRM 3D \xB7 vrm-sample"),
    paramsVrm,
    activeVrm,
    clickedVrmEmotion,
    activeVrmHappy,
    modalTextTail: textVrm.slice(0, 400)
  };
  log("[auto] avatar summary:", JSON.stringify({ ...summary, modalTextTail: void 0 }));
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "avatar_summary.json"), JSON.stringify(summary, null, 2));
  import_node_fs.default.writeFileSync(
    import_node_path.default.join(dir, "events.json"),
    JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2)
  );
  panelWin.webContents.send("charmy:automation", { action: "ui.close" });
  await sleep(400);
}
async function runVoiceScenario(client, dir) {
  log("[auto] scenario: voice");
  if (!panelWin) return;
  const js = async (code) => {
    try {
      return await panelWin.webContents.executeJavaScript(code, true);
    } catch (err) {
      log("[auto] voice js error:", String(err), "||", code.replace(/\s+/g, " ").slice(0, 120));
      throw err;
    }
  };
  const q = (sel) => `(() => { const el = document.querySelector(${JSON.stringify(sel)}); return el ? el.innerText : ''; })()`;
  const waitText = async (sel, needles, timeoutMs, label) => {
    const deadline = Date.now() + timeoutMs;
    let text = "";
    while (Date.now() < deadline) {
      text = String(await js(q(sel)));
      if (needles.some((n) => text.includes(n))) return text;
      await sleep(300);
    }
    log(`[auto] voice timeout waiting for ${label}: ${text.slice(0, 160)}`);
    return text;
  };
  const scrollTo = async (sel, block = "start") => {
    await js(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); if (el) el.scrollIntoView({ block: ${JSON.stringify(block)} }); })()`);
    await sleep(450);
  };
  panelWin.webContents.send("charmy:automation", { action: "ui.companion", companionId: "kana", tab: "voice" });
  await sleep(1e3);
  await js(`(() => { const m = document.querySelector('.modal-body'); if (m) m.scrollTop = 0; })()`);
  await sleep(300);
  await captureWindow(panelWin, dir, "voice-1-tab.png");
  const tabText = String(await js(`(() => { const m = document.querySelector('.modal-body'); return m ? m.innerText : ''; })()`));
  await scrollTo('[data-voice="root"]');
  const clipPath = process.env.CHARMY_VOICE_CLIP || import_node_path.default.join(ROOT, "data", "voices", "placeholder", "ref_ja.wav");
  const clipB64 = import_node_fs.default.readFileSync(clipPath).toString("base64");
  const clipName = import_node_path.default.basename(clipPath);
  const injected = await js(`(() => {
    const input = document.querySelector('[data-voice="file"]');
    if (!input) return 'no-input';
    const bin = atob(${JSON.stringify(clipB64)});
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const file = new File([bytes], ${JSON.stringify(clipName)}, { type: 'audio/wav' });
    const dt = new DataTransfer();
    dt.items.add(file);
    input.files = dt.files;
    input.dispatchEvent(new Event('change', { bubbles: true }));
    return 'injected:' + bytes.length;
  })()`);
  log(`[auto] voice clip ${injected} (${clipName})`);
  const status1 = await waitText('[data-voice="status"]', ["Klip gotowy", "B\u0142\u0105d"], 12e4, "prepare");
  await sleep(600);
  await scrollTo('[data-voice="warnings"]', "end").catch(() => void 0);
  await js(`(() => { const el = document.querySelector('[data-voice="root"]'); if (el) el.scrollIntoView({ block: 'start' }); })()`);
  await sleep(400);
  await captureWindow(panelWin, dir, "voice-2-prepared.png");
  const prepared = await js(`(() => ({
    status: (document.querySelector('[data-voice="status"]') || {}).innerText || '',
    chips: Array.from(document.querySelectorAll('[data-voice="root"] .pack-chip')).map((el) => el.textContent),
    transcript: (document.querySelector('[data-voice="transcript"]') || {}).value || '',
    warnings: Array.from(document.querySelectorAll('[data-voice="warnings"] li')).map((el) => el.textContent),
    hasClipAudio: !!document.querySelector('[data-voice="clip-audio"]'),
    saveDisabledBefore: !!document.querySelector('[data-voice="save"]')?.disabled,
  }))()`);
  await captureWindow(panelWin, dir, "voice-3-transcript.png");
  await scrollTo('[data-voice="test"]', "center");
  const clickedTest = await js(`(() => { const b = document.querySelector('[data-voice="test"]'); if (b && !b.disabled) { b.click(); return true; } return false; })()`);
  log(`[auto] voice click test: ${clickedTest}`);
  const testStatus = await waitText('[data-voice="test-status"]', ["OK \xB7", "B\u0142\u0105d syntezy"], 24e4, "test");
  await sleep(800);
  await js(`(() => { const b = document.querySelector('[data-voice="test"]'); if (b) b.scrollIntoView({ block: 'center' }); })()`);
  await sleep(400);
  await captureWindow(panelWin, dir, "voice-4-tested.png");
  const testInfo = await js(`(() => ({
    status: (document.querySelector('[data-voice="test-status"]') || {}).innerText || '',
    hasTestAudio: !!document.querySelector('[data-voice="test-audio"]'),
    audioSrcBytes: ((document.querySelector('[data-voice="test-audio"]') || {}).src || '').length,
  }))()`);
  await scrollTo('[data-voice="save"]', "center");
  const clickedSave = await js(`(() => { const b = document.querySelector('[data-voice="save"]'); if (b && !b.disabled) { b.click(); return true; } return false; })()`);
  log(`[auto] voice click save: ${clickedSave}`);
  const saveStatus = await waitText('[data-voice="save-status"]', ["Zapisano profil", "B\u0142\u0105d zapisu"], 2e4, "save");
  await sleep(900);
  await js(`(() => { const el = document.querySelector('[data-voice="root"]'); const last = el ? el.lastElementChild : null; if (last) last.scrollIntoView({ block: 'end' }); })()`);
  await sleep(400);
  await captureWindow(panelWin, dir, "voice-5-saved.png");
  const savedUi = await js(`(() => ({
    status: (document.querySelector('[data-voice="save-status"]') || {}).innerText || '',
    currentChips: Array.from(document.querySelectorAll('[data-voice="root"] .info-box .pack-chip')).map((el) => el.textContent),
  }))()`);
  const voiceDir = import_node_path.default.join(DATA_DIR, "voices", "kana-voice");
  const files = import_node_fs.default.existsSync(voiceDir) ? import_node_fs.default.readdirSync(voiceDir).sort() : [];
  let profile = null;
  try {
    profile = JSON.parse(import_node_fs.default.readFileSync(import_node_path.default.join(voiceDir, "profile.json"), "utf-8"));
  } catch {
    profile = null;
  }
  const kana = (client.snapshot?.companions || []).find((c) => c.id === "kana");
  const summary = {
    tabHasWizard: tabText.includes("Kreator g\u0142osu (M3-04)"),
    injected,
    prepared: { status: prepared.status, chips: prepared.chips, transcript: prepared.transcript, warnings: prepared.warnings, hasClipAudio: prepared.hasClipAudio },
    prepareOk: status1.includes("Klip gotowy"),
    transcriptChars: String(prepared.transcript || "").length,
    clickedTest,
    testStatus,
    testOk: testStatus.includes("OK \xB7"),
    testInfo,
    clickedSave,
    saveStatus,
    saveOk: saveStatus.includes("Zapisano profil"),
    savedUi,
    files,
    profile: profile ? { id: profile.id, name: profile.name, engine: profile.engine, language: profile.language, durationS: profile.durationS, transcript: profile.transcript, sampleRate: profile.sampleRate, rmsDb: profile.rmsDb } : null,
    snapshotVoice: kana ? { mode: kana.voice.mode, profile: kana.voice.profile, engine: kana.voice.engine, refAudio: kana.voice.refAudio, refText: kana.voice.refText } : null
  };
  log("[auto] voice summary:", JSON.stringify({ ...summary, prepared: { ...summary.prepared, transcript: `${summary.transcriptChars} chars` } }));
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "voice_summary.json"), JSON.stringify(summary, null, 2));
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "events.json"), JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2));
  panelWin.webContents.send("charmy:automation", { action: "ui.close" });
  await sleep(400);
}
async function runMoodScenario(client, dir) {
  log("[auto] scenario: mood");
  if (!panelWin) return;
  const js = async (code) => {
    try {
      return await panelWin.webContents.executeJavaScript(code, true);
    } catch (err) {
      log("[auto] mood js error:", String(err), "||", code.replace(/\s+/g, " ").slice(0, 120));
      throw err;
    }
  };
  const scrollTo = async (sel, block = "center") => {
    await js(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); if (el) el.scrollIntoView({ block: ${JSON.stringify(block)} }); })()`);
    await sleep(400);
  };
  panelWin.webContents.send("charmy:automation", { action: "ui.companion", companionId: "kana", tab: "memory" });
  await sleep(1e3);
  const deadline = Date.now() + 8e3;
  let hasMood = false;
  while (Date.now() < deadline) {
    hasMood = Boolean(await js(`!!document.querySelector('[data-memory="mood"]')`));
    if (hasMood) break;
    await sleep(200);
  }
  await sleep(500);
  await scrollTo('[data-memory="mood"]', "center");
  await sleep(500);
  await captureWindow(panelWin, dir, "mood-1-memory-tab.png");
  const memoryInfo = await js(`(() => ({
    moodLabel: (document.querySelector('[data-memory="mood-label"]') || {}).innerText || '',
    moodCard: (document.querySelector('[data-memory="mood"]') || {}).innerText || '',
    bars: Array.from(document.querySelectorAll('.bar')).map((b) => (b.innerText || '').replace(/\\s+/g, ' ').trim()),
  }))()`);
  panelWin.webContents.send("charmy:automation", { action: "ui.companion", companionId: "kana", tab: "persona" });
  await sleep(1400);
  const clickedPreview = await js(`(() => {
    const b = Array.from(document.querySelectorAll('button')).find((x) => (x.textContent || '').includes('Podgl\u0105d promptu') && !x.disabled);
    if (b) { b.click(); return true; }
    return false;
  })()`);
  const pdeadline = Date.now() + 8e3;
  let promptInfo = null;
  while (Date.now() < pdeadline) {
    promptInfo = await js(`(() => {
      const pre = document.querySelector('[data-persona="prompt"]');
      if (!pre) return null;
      const text = pre.innerText || '';
      const lines = text.split('\\n');
      const idx = lines.findIndex((l) => l.includes('Current mood:'));
      const lh = parseFloat(getComputedStyle(pre).lineHeight) || 17;
      if (idx >= 0) pre.scrollTop = Math.max(0, (idx - 3) * lh);
      const card = pre.closest('.persona-preview');
      if (card) card.scrollIntoView({ block: 'center' });
      return {
        idx,
        totalChars: text.length,
        moodBlock: idx >= 0 ? lines.slice(Math.max(0, idx - 1), idx + 6).join('\\n') : '',
      };
    })()`);
    if (promptInfo && promptInfo.idx >= 0) break;
    await sleep(300);
  }
  await sleep(900);
  const scrolled = await js(`(() => {
    const pre = document.querySelector('[data-persona="prompt"]');
    if (!pre) return { ok: false };
    const walker = document.createTreeWalker(pre, NodeFilter.SHOW_TEXT);
    let node = null;
    while ((node = walker.nextNode())) {
      const at = (node.textContent || '').indexOf('Current mood:');
      if (at >= 0) {
        const range = document.createRange();
        range.setStart(node, at);
        range.setEnd(node, Math.min((node.textContent || '').length, at + 1));
        const rect = range.getBoundingClientRect();
        const preRect = pre.getBoundingClientRect();
        pre.scrollTop = Math.max(0, pre.scrollTop + (rect.top - preRect.top) - 70);
        return { ok: true, scrollTop: pre.scrollTop, topDelta: rect.top - preRect.top };
      }
    }
    return { ok: false, reason: 'text-not-found' };
  })()`);
  log("[auto] mood prompt scroll:", JSON.stringify(scrolled));
  await sleep(350);
  await captureWindow(panelWin, dir, "mood-2-prompt-preview.png");
  const summary = {
    hasMood,
    moodLabel: memoryInfo.moodLabel,
    moodCard: memoryInfo.moodCard,
    bars: memoryInfo.bars,
    clickedPreview,
    promptHasMoodSection: !!promptInfo && promptInfo.idx >= 0,
    promptMoodBlock: promptInfo ? promptInfo.moodBlock : "",
    promptChars: promptInfo ? promptInfo.totalChars : 0,
    promptScroll: scrolled
  };
  log("[auto] mood summary:", JSON.stringify({ ...summary, moodCard: summary.moodCard.slice(0, 140) }));
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "mood_summary.json"), JSON.stringify(summary, null, 2));
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "events.json"), JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2));
  panelWin.webContents.send("charmy:automation", { action: "ui.close" });
  await sleep(400);
}
async function runDesktopScenario(client, dir) {
  log("[auto] scenario: desktop");
  if (!panelWin) return;
  const js = async (code) => {
    try {
      return await panelWin.webContents.executeJavaScript(code, true);
    } catch (err) {
      log("[auto] desktop js error:", String(err), "||", code.replace(/\s+/g, " ").slice(0, 120));
      throw err;
    }
  };
  const autoFile = autostartFilePath();
  const menuFile = menuEntryPath();
  panelWin.webContents.send("charmy:automation", { action: "ui.global", tab: "general" });
  await sleep(1e3);
  const deadline = Date.now() + 8e3;
  let ready = false;
  while (Date.now() < deadline) {
    ready = Boolean(await js(`!!document.querySelector('[data-autostart="card"] input[type="checkbox"]')`));
    if (ready) break;
    await sleep(150);
  }
  await sleep(300);
  await js(`(() => { const el = document.querySelector('[data-autostart="card"]'); if (el) el.scrollIntoView({ block: 'center' }); })()`);
  await sleep(450);
  await captureWindow(panelWin, dir, "desktop-1-autostart-off.png");
  const before = await js(`(() => ({
    card: (document.querySelector('[data-autostart="card"]') || {}).innerText || '',
    exec: (document.querySelector('[data-autostart="exec"]') || {}).innerText || '',
    checked: !!document.querySelector('[data-autostart="card"] input[type="checkbox"]')?.checked,
  }))()`);
  const clickedOn = await js(`(() => {
    const el = document.querySelector('[data-autostart="card"] input[type="checkbox"]');
    if (el && !el.disabled && !el.checked) { el.click(); return true; }
    return false;
  })()`);
  let existsAfterOn = false;
  const d2 = Date.now() + 6e3;
  while (Date.now() < d2) {
    existsAfterOn = import_node_fs.default.existsSync(autoFile);
    if (existsAfterOn) break;
    await sleep(150);
  }
  await sleep(700);
  await js(`(() => { const el = document.querySelector('[data-autostart="card"]'); if (el) el.scrollIntoView({ block: 'center' }); })()`);
  await sleep(350);
  await captureWindow(panelWin, dir, "desktop-2-autostart-on.png");
  const afterOn = await js(`(() => ({
    card: (document.querySelector('[data-autostart="card"]') || {}).innerText || '',
    exec: (document.querySelector('[data-autostart="exec"]') || {}).innerText || '',
    checked: !!document.querySelector('[data-autostart="card"] input[type="checkbox"]')?.checked,
  }))()`);
  const entryText = existsAfterOn ? import_node_fs.default.readFileSync(autoFile, "utf-8") : "";
  const clickedOff = await js(`(() => {
    const el = document.querySelector('[data-autostart="card"] input[type="checkbox"]');
    if (el && !el.disabled && el.checked) { el.click(); return true; }
    return false;
  })()`);
  await sleep(800);
  const removedAfterOff = !import_node_fs.default.existsSync(autoFile);
  const afterOff = await js(`(() => ({
    card: (document.querySelector('[data-autostart="card"]') || {}).innerText || '',
    checked: !!document.querySelector('[data-autostart="card"] input[type="checkbox"]')?.checked,
  }))()`);
  const summary = {
    ready,
    before,
    menuEntryInstalled: import_node_fs.default.existsSync(menuFile),
    menuEntryPath: menuFile,
    menuEntryText: import_node_fs.default.existsSync(menuFile) ? import_node_fs.default.readFileSync(menuFile, "utf-8") : "",
    clickedOn,
    existsAfterOn,
    autoFile,
    afterOn,
    entryText,
    entryHasExec: entryText.includes("scripts/run.sh"),
    entryHasAutostartEnabled: entryText.includes("X-GNOME-Autostart-enabled=true"),
    clickedOff,
    removedAfterOff,
    afterOff
  };
  log("[auto] desktop summary:", JSON.stringify({ ...summary, entryText: void 0, menuEntryText: void 0 }));
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "desktop_summary.json"), JSON.stringify(summary, null, 2));
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "events.json"), JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2));
  panelWin.webContents.send("charmy:automation", { action: "ui.close" });
  await sleep(400);
}
async function runMemoryV2Scenario(client, dir) {
  log("[auto] scenario: memoryv2");
  if (!panelWin) return;
  const js = async (code) => {
    try {
      return await panelWin.webContents.executeJavaScript(code, true);
    } catch (err) {
      log("[auto] memoryv2 js error:", String(err), "||", code.replace(/\s+/g, " ").slice(0, 120));
      throw err;
    }
  };
  const textOf = async (sel) => String(await js(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); return el ? el.innerText : ''; })()`));
  const scrollTo = async (sel, block = "start") => {
    await js(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); if (el) el.scrollIntoView({ block: ${JSON.stringify(block)} }); })()`);
    await sleep(400);
  };
  panelWin.webContents.send("charmy:automation", { action: "ui.companion", companionId: "kana", tab: "memory" });
  await sleep(1e3);
  const deadline = Date.now() + 8e3;
  let ready = false;
  while (Date.now() < deadline) {
    ready = Boolean(await js(`!!document.querySelector('[data-memory="consolidation"]') && !!document.querySelector('[data-memory="consolidate"]')`));
    if (ready) break;
    await sleep(200);
  }
  await sleep(400);
  await scrollTo('[data-memory="consolidation"]', "center");
  await sleep(400);
  await captureWindow(panelWin, dir, "memoryv2-1-before.png");
  const before = {
    status: await textOf('[data-memory="consolidation-status"]'),
    report: await textOf('[data-memory="consolidation-report"]'),
    count: await textOf('[data-memory="consolidation-count"]'),
    contradictionChain: await textOf('[data-memory="contradiction-chain"]'),
    facts: await js(`(() => Array.from(document.querySelectorAll('[data-memory-fact]')).map((el) => (el.innerText || '').replace(/\\s+/g, ' ').trim()))()`)
  };
  const clicked = await js(`(() => {
    const b = document.querySelector('[data-memory="consolidate"]');
    if (b && !b.disabled) { b.click(); return true; }
    return false;
  })()`);
  let afterCount = "";
  const d2 = Date.now() + 12e3;
  while (Date.now() < d2) {
    afterCount = (await textOf('[data-memory="consolidation-count"]')).trim();
    if (afterCount === "2") break;
    await sleep(200);
  }
  await sleep(900);
  await scrollTo('[data-memory="consolidation"]', "center");
  await sleep(450);
  await captureWindow(panelWin, dir, "memoryv2-2-consolidated.png");
  const after = {
    count: await textOf('[data-memory="consolidation-count"]'),
    status: await textOf('[data-memory="consolidation-status"]'),
    report: await textOf('[data-memory="consolidation-report"]'),
    contradictionChain: await textOf('[data-memory="contradiction-chain"]'),
    facts: await js(`(() => Array.from(document.querySelectorAll('[data-memory-fact]')).map((el) => (el.innerText || '').replace(/\\s+/g, ' ').trim()))()`)
  };
  await scrollTo('[data-memory="episodes"]', "start");
  await sleep(450);
  await captureWindow(panelWin, dir, "memoryv2-3-after-lists.png");
  const lists = {
    episodes: await js(`(() => Array.from(document.querySelectorAll('[data-memory="episodes"] .memory-item')).map((el) => (el.innerText || '').replace(/\\s+/g, ' ').trim()))()`),
    loops: await js(`(() => Array.from(document.querySelectorAll('[data-memory="loops"] .memory-item')).map((el) => (el.innerText || '').replace(/\\s+/g, ' ').trim()))()`)
  };
  let logEntries = [];
  try {
    const logFile = import_node_path.default.join(LOGS_DIR, "consolidation.jsonl");
    logEntries = import_node_fs.default.readFileSync(logFile, "utf-8").split("\n").filter((line) => line.trim()).map((line) => JSON.parse(line));
  } catch {
    logEntries = [];
  }
  const manual = logEntries.find((e) => e.source === "manual");
  const summary = {
    ready,
    clicked,
    before,
    afterCount,
    after,
    lists,
    manualLog: manual ? { companionId: manual.companionId, source: manual.source, report: manual.report } : null
  };
  log("[auto] memoryv2 summary:", JSON.stringify({ ...summary, before: { ...before, facts: before.facts.length }, after: { ...after, facts: after.facts.length }, lists: { episodes: lists.episodes.length, loops: lists.loops.length } }));
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "memoryv2_summary.json"), JSON.stringify(summary, null, 2));
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "events.json"), JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2));
  panelWin.webContents.send("charmy:automation", { action: "ui.close" });
  await sleep(400);
}
async function runAutonomyV2Scenario(client, dir) {
  log("[auto] scenario: autonomyv2");
  if (!panelWin) return;
  const js = async (code) => {
    try {
      return await panelWin.webContents.executeJavaScript(code, true);
    } catch (err) {
      log("[auto] autonomyv2 js error:", String(err), "||", code.replace(/\s+/g, " ").slice(0, 120));
      throw err;
    }
  };
  const textOf = async (sel) => String(await js(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); return el ? el.innerText : ''; })()`));
  const scrollTo = async (sel, block = "center") => {
    await js(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); if (el) el.scrollIntoView({ block: ${JSON.stringify(block)} }); })()`);
    await sleep(400);
  };
  panelWin.webContents.send("charmy:automation", { action: "ui.global", tab: "autonomy" });
  await sleep(1e3);
  const deadline = Date.now() + 8e3;
  let ready = false;
  while (Date.now() < deadline) {
    ready = Boolean(await js(`!!document.querySelector('[data-autonomy-focus="work"]')`));
    if (ready) break;
    await sleep(200);
  }
  await sleep(300);
  const before = {
    focusText: await textOf('[data-autonomy="focus-setting"]'),
    active: await js(
      `(() => Array.from(document.querySelectorAll('[data-autonomy-focus]')).filter((b) => b.getAttribute('aria-pressed') === 'true').map((b) => b.getAttribute('data-autonomy-focus')))()`
    )
  };
  const clicked = await js(`(() => {
    const b = document.querySelector('[data-autonomy-focus="work"]');
    if (b && !b.disabled) { b.click(); return true; }
    return false;
  })()`);
  let active = "";
  const d2 = Date.now() + 6e3;
  while (Date.now() < d2) {
    active = String(
      await js(
        `(() => Array.from(document.querySelectorAll('[data-autonomy-focus]')).filter((b) => b.getAttribute('aria-pressed') === 'true').map((b) => b.getAttribute('data-autonomy-focus')).join(','))()`
      )
    );
    if (active === "work") break;
    await sleep(150);
  }
  await sleep(600);
  await scrollTo('[data-autonomy="focus-setting"]', "center");
  await sleep(400);
  await captureWindow(panelWin, dir, "autonomyv2-1-focus-settings.png");
  const settingsInfo = await js(`(() => ({
    focusText: (document.querySelector('[data-autonomy="focus-setting"]') || {}).innerText || '',
    minGapValue: (document.querySelector('[data-autonomy="min-gap"] input') || {}).value || '',
    active: Array.from(document.querySelectorAll('[data-autonomy-focus]')).filter((b) => b.getAttribute('aria-pressed') === 'true').map((b) => b.getAttribute('data-autonomy-focus')),
  }))()`);
  panelWin.webContents.send("charmy:automation", { action: "ui.close" });
  await sleep(800);
  const cardDeadline = Date.now() + 8e3;
  let cardReady = false;
  while (Date.now() < cardDeadline) {
    cardReady = Boolean(await js(`!!document.querySelector('[data-autonomy="card"]')`));
    if (cardReady) break;
    await sleep(200);
  }
  await sleep(400);
  await scrollTo('[data-autonomy="card"]', "center");
  await sleep(500);
  await captureWindow(panelWin, dir, "autonomyv2-2-panel-history.png");
  const cardInfo = await js(`(() => ({
    badge: (document.querySelector('[data-autonomy="focus-badge"]') || {}).innerText || '',
    history: Array.from(document.querySelectorAll('[data-autonomy="history"] li')).map((el) => (el.innerText || '').replace(/\\s+/g, ' ').trim()),
    cardText: (document.querySelector('[data-autonomy="card"]') || {}).innerText || '',
  }))()`);
  const snapshot = client.snapshot || {};
  const summary = {
    ready,
    clicked,
    before,
    active,
    settingsInfo,
    cardReady,
    cardInfo,
    snapshotFocusMode: snapshot.autonomy?.focusMode ?? null,
    snapshotHistoryLen: Array.isArray(snapshot.autonomy?.history) ? snapshot.autonomy.history.length : 0
  };
  log("[auto] autonomyv2 summary:", JSON.stringify({ ...summary, settingsInfo: { ...summary.settingsInfo, focusText: void 0 }, cardInfo: { badge: cardInfo.badge, historyCount: cardInfo.history.length } }));
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "autonomyv2_summary.json"), JSON.stringify(summary, null, 2));
  import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "events.json"), JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2));
}
async function runAutomation() {
  const dir = process.env.CHARMY_SHOT_DIR;
  if (!dir) return;
  const scenario = process.env.CHARMY_SHOT_SCENARIO || "m1";
  import_node_fs.default.mkdirSync(dir, { recursive: true });
  const rt = await coreReady;
  if (!rt) {
    log("[auto] core not ready, aborting automation");
    setTimeout(() => import_electron.app.quit(), 500);
    return;
  }
  try {
    if (scenario === "panel") {
      await Promise.all([windowLoads.panel, windowLoads.overlay]);
      await sleep(2500);
      await captureWindow(panelWin, dir, "panel.png");
      return;
    }
    const client = new AutoCoreClient(rt);
    await client.connect();
    log("[auto] connected; scenario m1");
    await Promise.all([windowLoads.panel, windowLoads.overlay]);
    await sleep(1500);
    if (scenario === "interact") {
      await runInteractionScenario(client, dir);
      return;
    }
    if (scenario === "autonomy") {
      await runAutonomyScenario(client, dir);
      return;
    }
    if (scenario === "ptt") {
      await runPttScenario(client, dir);
      return;
    }
    if (scenario === "stream") {
      await runStreamScenario(client, dir);
      return;
    }
    if (scenario === "diagnostics") {
      await runDiagnosticsScenario(client, dir);
      return;
    }
    if (scenario === "packs") {
      await runPacksScenario(client, dir);
      return;
    }
    if (scenario === "persona") {
      await runPersonaScenario(client, dir);
      return;
    }
    if (scenario === "avatar") {
      await runAvatarScenario(client, dir);
      return;
    }
    if (scenario === "voice") {
      await runVoiceScenario(client, dir);
      return;
    }
    if (scenario === "mood") {
      await runMoodScenario(client, dir);
      return;
    }
    if (scenario === "desktop") {
      await runDesktopScenario(client, dir);
      return;
    }
    if (scenario === "memoryv2") {
      await runMemoryV2Scenario(client, dir);
      return;
    }
    if (scenario === "autonomyv2") {
      await runAutonomyV2Scenario(client, dir);
      return;
    }
    const companions = client.snapshot?.companions || [];
    const first = companions.find((c) => c.avatar?.type === "live2d") || companions[0];
    const second = companions.find((c) => c.id !== first?.id);
    let firstIdx = 0;
    if (first && client.snapshot?.activeCompanionId !== first.id) {
      const idx = client.events.length;
      client.send("companion.activate", { companionId: first.id });
      await client.waitFor("activate first", (ev) => ev.type === "snapshot" && ev.payload?.activeCompanionId === first.id, 15e3, idx);
      firstIdx = idx;
    }
    await sleep(800);
    await captureWindow(panelWin, dir, "M1-01-panel.png");
    if (first) {
      const greetLine = await client.waitFor(
        "first greeting line",
        (ev) => ev.type === "utterance.line" && ev.payload?.companionId === first.id && String(ev.payload?.turnId || "").startsWith("greet"),
        12e4,
        firstIdx
      );
      if (greetLine) {
        const greetAudio = await client.waitFor(
          "first greeting audio",
          (ev) => isLineAudioStart(ev, greetLine.payload.lineId),
          12e4,
          firstIdx
        );
        await sleep(bubbleWaitMs(greetAudio));
        await captureWindow(overlayWin, dir, "M1-02-overlay-greeting.png");
        await client.waitFor("first greeting end", (ev) => ev.type === "utterance.end" && ev.payload?.turnId === greetLine.payload.turnId, 12e4, firstIdx);
        await sleep(2800);
      }
      await captureWindow(overlayWin, dir, "M1-03-overlay-idle.png");
    }
    const startIdx = client.events.length;
    client.send("user.text", { text: "Cze\u015B\u0107 Kana. Mia\u0142em dzisiaj d\u0142ugi dzie\u0144 przy komputerze. Powiedz co\u015B od siebie." });
    const chatEvent = await client.waitFor(
      "chat outcome",
      (ev) => {
        if (!ev.payload || ev.payload.companionId !== first?.id) return false;
        const t = String(ev.payload.turnId || "");
        if (t.startsWith("greet") || t.startsWith("auto") || t.startsWith("react") || t.startsWith("tts-test")) return false;
        if (ev.type === "utterance.line") return true;
        if (ev.type === "utterance.end") return true;
        return false;
      },
      15e4,
      startIdx
    );
    if (chatEvent && chatEvent.type === "utterance.line") {
      const turnId = chatEvent.payload.turnId;
      const lineId = chatEvent.payload.lineId;
      const audioEv = await client.waitFor(
        "chat first audio",
        (ev) => isLineAudioStart(ev, lineId),
        15e4,
        startIdx
      );
      await sleep(bubbleWaitMs(audioEv));
      await captureWindow(overlayWin, dir, "M1-04-overlay-chat.png");
      await captureWindow(panelWin, dir, "M1-05-panel-chat.png");
      await client.waitFor("chat end", (ev) => ev.type === "utterance.end" && ev.payload?.turnId === turnId, 15e4, startIdx);
      await sleep(3e3);
    } else {
      await captureWindow(overlayWin, dir, "M1-04-overlay-chat.png");
      await captureWindow(panelWin, dir, "M1-05-panel-chat.png");
    }
    {
      const idx3 = client.events.length;
      client.send("user.text", { text: "A tak w og\xF3le, mam na imi\u0119 \u0141ukasz i lubi\u0119 herbat\u0119." });
      const secondLine = await client.waitFor(
        "second chat line",
        (ev) => ev.type === "utterance.line" && ev.payload?.companionId === first?.id && !String(ev.payload?.turnId || "").startsWith("greet") && !String(ev.payload?.turnId || "").startsWith("auto") && !String(ev.payload?.turnId || "").startsWith("react"),
        15e4,
        idx3
      );
      if (secondLine) {
        const turnId = secondLine.payload.turnId;
        await client.waitFor("second chat end", (ev) => ev.type === "utterance.end" && ev.payload?.turnId === turnId, 15e4, idx3);
        await sleep(3800);
      }
    }
    const activeId = first?.id || client.snapshot?.activeCompanionId || "kana";
    panelWin?.webContents.send("charmy:automation", { action: "ui.companion", companionId: activeId, tab: "memory" });
    await sleep(1500);
    await captureWindow(panelWin, dir, "M1-06-panel-memory.png");
    panelWin?.webContents.send("charmy:automation", { action: "ui.close" });
    await sleep(400);
    if (second) {
      const idx2 = client.events.length;
      client.send("companion.activate", { companionId: second.id });
      const greetLine = await client.waitFor(
        "second companion greeting line",
        (ev) => ev.type === "utterance.line" && ev.payload?.companionId === second.id && String(ev.payload?.turnId || "").startsWith("greet"),
        12e4,
        idx2
      );
      if (greetLine) {
        const greetAudio = await client.waitFor(
          "second companion audio",
          (ev) => isLineAudioStart(ev, greetLine.payload.lineId),
          12e4,
          idx2
        );
        await sleep(bubbleWaitMs(greetAudio));
        await captureWindow(overlayWin, dir, "M1-07-overlay-vrm.png");
        await client.waitFor("second companion end", (ev) => ev.type === "utterance.end" && ev.payload?.turnId === greetLine.payload.turnId, 12e4, idx2);
        await sleep(2800);
      } else {
        await captureWindow(overlayWin, dir, "M1-07-overlay-vrm.png");
      }
      await captureWindow(panelWin, dir, "M1-08-panel-switched.png");
    }
    panelWin?.webContents.send("charmy:automation", { action: "ui.global", tab: "general" });
    await sleep(1e3);
    await captureWindow(panelWin, dir, "M1-09-panel-global.png");
    panelWin?.webContents.send("charmy:automation", { action: "ui.close" });
    await sleep(300);
    const summary = client.events.map((ev) => ({ type: ev.type, payload: ev.payload }));
    import_node_fs.default.writeFileSync(import_node_path.default.join(dir, "events.json"), JSON.stringify(summary, null, 2));
    client.close();
    log("[auto] automation complete");
  } catch (err) {
    log("[auto] automation failed", String(err));
  } finally {
    await sleep(600);
    isQuitting = true;
    if (process.env.CHARMY_AUTO_QUIT === "1") import_electron.app.quit();
  }
}
var coreReady = Promise.resolve(null);
var gotLock = import_electron.app.requestSingleInstanceLock();
if (!gotLock) {
  import_electron.app.quit();
} else {
  import_electron.app.on("second-instance", () => showPanel());
  import_electron.app.commandLine.appendSwitch("autoplay-policy", "no-user-gesture-required");
  if (process.env.CHARMY_DISABLE_GPU === "1") import_electron.app.disableHardwareAcceleration();
  import_electron.app.whenReady().then(async () => {
    seedPackagedHome();
    registerIpc();
    if (!DEV) await startStaticServer();
    coreReady = ensureCore();
    panelWin = createPanelWindow();
    overlayWin = createOverlayWindow();
    createTray();
    startCursorPolling();
    setupUiohook();
    registerPtt("F9");
    log("app ready; root =", ROOT, "data =", DATA_DIR);
    if (process.env.CHARMY_SHOT_DIR) {
      void runAutomation();
    }
  });
  import_electron.app.on("before-quit", () => {
    isQuitting = true;
    if (cursorTimer) clearInterval(cursorTimer);
    import_electron.globalShortcut.unregisterAll();
    try {
      const uio = globalThis.__charmyUio;
      uio?.uIOhook?.stop();
    } catch {
    }
    if (spawnedCore && !spawnedCore.killed) {
      spawnedCore.kill("SIGTERM");
    }
    try {
      staticServer?.close();
    } catch {
    }
  });
  import_electron.app.on("window-all-closed", () => {
    if (isQuitting) import_electron.app.quit();
  });
}
