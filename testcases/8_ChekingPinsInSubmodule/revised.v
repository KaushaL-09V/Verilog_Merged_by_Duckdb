module temdcu_dp0_1_shrunk (
    in0,
    in1,
    in2,
    in3,
    out1,
    out0
);
    input  in0;
    input  in1;
    input  in2;
    input  in3;
    output out0;
    output out1;

    // Use only first two pins internally
    INVD1BWP7T g1 (.I(in0), .ZN(out0));
    XOR2D1BWP7THVT g2 (.A1(in0), .A2(in1), .Z(out1));

endmodule



module temdcu_dp0_2_shrunk (
    in0,
    in1,
    in2,
    in3,
    out1,
    out0
);

    input  in0;
    input  in1;
    input  in2;
    input  in3;
    output out0;
    output out1;

    BUFFD1BWP7T g3 (.I(in0), .Z(out0));

    // new 4-input logic
    wire tmp;

    ND2D1BWP7THVT g4 (.A1(in0), .A2(in1), .ZN(tmp));
    XOR2D1BWP7THVT g5 (.A1(tmp), .A2(in2), .Z(out1));

endmodule



module temdcu_dp0_3_shrunk (
    in0,
    out0
);
    input  in0;
    output out0;

    BUFFD1BWP7T g6 (.I(in0), .Z(out0));

endmodule



module temdcu_dp0_4_shrunk (
    in0,
    out0
);
    input  in0;
    output out0;

    INVD1BWP7T g7 (.I(in0), .ZN(out0));

endmodule



module top_temdcu_dp (
    top_in0,
    top_in1,
    top_in2,
    top_in3,
    top_in4,
    top_in5,
    top_out0,
    top_out1,
    top_out2,
    top_out3,
    top_out4,
    top_out5
);

    input  top_in0, top_in1, top_in2, top_in3, top_in4, top_in5;
    output top_out0, top_out1, top_out2, top_out3, top_out4, top_out5;

    wire a0,a1,a2,a3,a4,a5;
    wire b0,b1,b2,b3,b4,b5;
    wire c0,c1,c2,c3,c4,c5;
    wire d0,d1,d2,d3,d4,d5;

    wire e0,e1,e2,e3;

    //---------------- Stage 1 ----------------
    temdcu_dp0_1_shrunk U1 (
        .in0(top_in0), .in1(top_in1),
        .in2(top_in2), .in3(top_in3),
        .out0(a0), .out1(a1)
    );

    temdcu_dp0_1_shrunk U2 (
        .in0(top_in2), .in1(top_in3),
        .in2(top_in4), .in3(top_in5),
        .out0(a2), .out1(a3)
    );

    temdcu_dp0_1_shrunk U3 (
        .in0(top_in4), .in1(top_in5),
        .in2(top_in0), .in3(top_in1),
        .out0(a4), .out1(a5)
    );


    //---------------- Stage 2 ----------------
    temdcu_dp0_2_shrunk U4 (
        .in0(a0), .in1(a1),
        .in2(a2), .in3(a3),
        .out0(b0), .out1(b1)
    );

    temdcu_dp0_2_shrunk U5 (
        .in0(a2), .in1(a3),
        .in2(a4), .in3(a5),
        .out0(b2), .out1(b3)
    );

    temdcu_dp0_2_shrunk U6 (
        .in0(a4), .in1(a5),
        .in2(a0), .in3(a1),
        .out0(b4), .out1(b5)
    );


    //---------------- Reconvergent logic ----------------
    XOR2D1BWP7THVT R0 (.A1(b0), .A2(b3), .Z(d0));
    XOR2D1BWP7THVT R1 (.A1(b2), .A2(b5), .Z(d1));


    //---------------- Final buffering ----------------
    temdcu_dp0_3_shrunk U10 (.in0(d0), .out0(top_out0));
    temdcu_dp0_3_shrunk U11 (.in0(d1), .out0(top_out1));

    temdcu_dp0_4_shrunk U12 (.in0(d0), .out0(top_out2));
    temdcu_dp0_4_shrunk U13 (.in0(d1), .out0(top_out3));

endmodule